import Foundation

public enum LlamaError: LocalizedError, Sendable {
    case modelNotFound(String)
    case invalidModelFile(String)
    case insufficientMemory(requiredMB: Int, availableMB: Int)
    case couldNotLoadModel(String)
    case couldNotInitializeContext
    case contextLimitExceeded
    case decodeFailed(Int32)
    case simulatorUnsupported

    public var errorDescription: String? {
        switch self {
        case .modelNotFound(let path):
            return "Model file not found at: \(path)"
        case .invalidModelFile(let reason):
            return "Invalid or corrupted GGUF model file: \(reason)"
        case .insufficientMemory(let requiredMB, let availableMB):
            return "Not enough available memory to load model safely (needs ~\(requiredMB) MB, available ~\(availableMB) MB)."
        case .couldNotLoadModel(let path):
            return "Failed to load model weights from: \(path)"
        case .couldNotInitializeContext:
            return "Failed to initialize llama execution context."
        case .contextLimitExceeded:
            return "Input prompt exceeds model context window."
        case .decodeFailed(let code):
            return "Model decode step failed with code \(code)."
        case .simulatorUnsupported:
            return "Native llama.cpp Metal inference requires a physical iOS device; Simulator uses the verified heuristic engine."
        }
    }
}

#if canImport(llama) && !targetEnvironment(simulator)
import llama

private enum LlamaBackendOnce {
    static let initialize: Void = {
        llama_backend_init()
    }()
}

@discardableResult
private func llamaBatchAddHelper(
    _ batch: OpaquePointer,
    _ id: llama_token,
    _ pos: llama_pos,
    _ seqId: llama_seq_id,
    _ logits: Bool
) -> Int32 {
    let idx = llama_batch_ext_add_token(batch, seqId, id)
    if idx < 0 {
        return idx
    }
    var p = pos
    _ = llama_batch_ext_set_pos(batch, idx, &p)
    _ = llama_batch_ext_set_output_logits(batch, idx, logits)
    return idx
}

public final class LlamaContext: @unchecked Sendable {
    private var model: OpaquePointer?
    private var context: OpaquePointer?
    private var vocab: OpaquePointer?
    private var sampling: UnsafeMutablePointer<llama_sampler>?
    private var batch: OpaquePointer?

    private var tokensList: [llama_token] = []
    private var temporaryInvalidCchars: [CChar] = []
    private let lock = NSLock()
    private var isClosed: Bool = false

    public var isDone: Bool = false
    public var maxPosition: Int32 = 1024
    public var currentPosition: Int32 = 0
    public var decodedTokensCount: Int32 = 0

    public init?(model: OpaquePointer, context: OpaquePointer) {
        guard let vocabPtr = llama_model_get_vocab(model),
              let batchPtr = llama_batch_ext_init(context) else {
            return nil
        }

        let sparams = llama_sampler_chain_default_params()
        guard let samplerPtr = llama_sampler_chain_init(sparams) else {
            llama_batch_ext_free(batchPtr)
            return nil
        }

        if let topK = llama_sampler_init_top_k(40) {
            llama_sampler_chain_add(samplerPtr, topK)
        }
        if let topP = llama_sampler_init_top_p(0.9, 1) {
            llama_sampler_chain_add(samplerPtr, topP)
        }
        if let temp = llama_sampler_init_temp(0.35) {
            llama_sampler_chain_add(samplerPtr, temp)
        }
        if let dist = llama_sampler_init_dist(42) {
            llama_sampler_chain_add(samplerPtr, dist)
        }

        self.model = model
        self.context = context
        self.vocab = vocabPtr
        self.batch = batchPtr
        self.sampling = samplerPtr
    }

    deinit {
        close()
    }

    /// Idempotent cleanup — safe to call from both `defer` and `deinit` without double-free.
    public func close() {
        lock.lock()
        defer { lock.unlock() }

        guard !isClosed else { return }
        isClosed = true

        if let s = sampling {
            llama_sampler_free(s)
            sampling = nil
        }
        if let b = batch {
            llama_batch_ext_free(b)
            batch = nil
        }
        if let c = context {
            llama_free(c)
            context = nil
        }
        if let m = model {
            llama_model_free(m)
            model = nil
        }
        vocab = nil
    }

    public static func validateGGUFFile(atPath path: String) throws -> UInt64 {
        guard FileManager.default.fileExists(atPath: path) else {
            throw LlamaError.modelNotFound(path)
        }
        let attrs = try FileManager.default.attributesOfItem(atPath: path)
        let fileSize = (attrs[.size] as? NSNumber)?.uint64Value ?? 0
        guard fileSize >= 1_000_000 else {
            throw LlamaError.invalidModelFile("File size (\(fileSize) bytes) is too small to be a valid GGUF model.")
        }
        guard let handle = FileHandle(forReadingAtPath: path) else {
            throw LlamaError.invalidModelFile("Unable to open file handle.")
        }
        defer { try? handle.close() }
        let magic = handle.readData(ofLength: 4)
        // GGUF magic bytes = "GGUF"
        guard magic == Data([0x47, 0x47, 0x55, 0x46]) else {
            throw LlamaError.invalidModelFile("Missing GGUF header (file may be an incomplete or HTML error download).")
        }
        return fileSize
    }

    public static func createContext(
        path: String,
        contextLength: Int32 = 1536,
        gpuLayers: Int32 = 99
    ) throws -> LlamaContext {
        _ = try validateGGUFFile(atPath: path)
        _ = LlamaBackendOnce.initialize

        var modelParams = llama_model_default_params()

        #if targetEnvironment(simulator)
        modelParams.n_gpu_layers = 0
        #else
        modelParams.n_gpu_layers = gpuLayers
        #endif

        guard let loadedModel = llama_model_load_from_file(path, modelParams) else {
            throw LlamaError.couldNotLoadModel(path)
        }

        let threadCount = max(1, min(6, ProcessInfo.processInfo.activeProcessorCount - 1))
        var ctxParams = llama_context_default_params()
        ctxParams.n_ctx = UInt32(max(512, contextLength))
        ctxParams.n_batch = UInt32(min(512, max(128, contextLength / 2)))
        ctxParams.n_threads = Int32(threadCount)
        ctxParams.n_threads_batch = Int32(threadCount)

        guard let loadedCtx = llama_init_from_model(loadedModel, ctxParams) else {
            llama_model_free(loadedModel)
            throw LlamaError.couldNotInitializeContext
        }

        guard let instance = LlamaContext(model: loadedModel, context: loadedCtx) else {
            llama_free(loadedCtx)
            llama_model_free(loadedModel)
            throw LlamaError.couldNotInitializeContext
        }

        return instance
    }

    public func getModelDescription() -> String {
        lock.lock()
        defer { lock.unlock() }
        guard !isClosed, let model else { return "Closed" }

        let buffer = UnsafeMutablePointer<Int8>.allocate(capacity: 256)
        buffer.initialize(repeating: 0, count: 256)
        defer { buffer.deallocate() }

        let count = llama_model_desc(model, buffer, 256)
        guard count > 0 else { return "GGUF Model" }
        let safeCount = min(Int(count), 255)
        let bp = UnsafeBufferPointer(start: buffer, count: safeCount)
        return String(decoding: bp.map { UInt8(bitPattern: $0) }, as: UTF8.self)
    }

    public func startCompletion(prompt: String, maxNewTokens: Int32 = 384) throws {
        lock.lock()
        defer { lock.unlock() }
        guard !isClosed, let context, let batch else {
            throw LlamaError.couldNotInitializeContext
        }

        tokensList = tokenize(text: prompt, addBos: true)
        temporaryInvalidCchars.removeAll()
        isDone = false

        guard !tokensList.isEmpty else {
            throw LlamaError.couldNotInitializeContext
        }

        let nCtx = Int32(llama_n_ctx(context))
        guard Int32(tokensList.count) < nCtx - 8 else {
            throw LlamaError.contextLimitExceeded
        }

        maxPosition = min(nCtx - 1, Int32(tokensList.count) + maxNewTokens)

        let nBatch = max(1, Int(llama_n_batch(context)))
        var offset = 0
        while offset < tokensList.count {
            let chunkEnd = min(tokensList.count, offset + nBatch)
            llama_batch_ext_clear(batch)
            for i in offset..<chunkEnd {
                let isLastPromptToken = (i == tokensList.count - 1)
                let addedIdx = llamaBatchAddHelper(batch, tokensList[i], Int32(i), 0, isLastPromptToken)
                if addedIdx < 0 {
                    throw LlamaError.decodeFailed(addedIdx)
                }
            }
            let status = llama_process(context, LLAMA_PROCESS_TYPE_DECODE, batch)
            if status != 0 {
                throw LlamaError.decodeFailed(status)
            }
            offset = chunkEnd
        }

        currentPosition = Int32(tokensList.count)
        decodedTokensCount = 0
    }

    public func stepCompletion() -> String? {
        lock.lock()
        defer { lock.unlock() }

        guard !isClosed, !isDone, let context, let vocab, let sampling, let batch else {
            return nil
        }

        let nCtx = Int32(llama_n_ctx(context))
        if currentPosition >= maxPosition || currentPosition >= nCtx - 1 {
            isDone = true
            return flushPendingUTF8()
        }

        let newTokenId = llama_sampler_sample(sampling, context, -1)
        if llama_vocab_is_eog(vocab, newTokenId) {
            isDone = true
            return flushPendingUTF8()
        }

        let piece = tokenToPiece(token: newTokenId)
        temporaryInvalidCchars.append(contentsOf: piece)

        var resultText = ""
        let uint8Bytes = temporaryInvalidCchars.map { UInt8(bitPattern: $0) }
        if let validStr = String(bytes: uint8Bytes, encoding: .utf8) {
            resultText = validStr
            temporaryInvalidCchars.removeAll()
        }

        llama_batch_ext_clear(batch)
        let addedIdx = llamaBatchAddHelper(batch, newTokenId, currentPosition, 0, true)
        if addedIdx < 0 {
            isDone = true
            return resultText.isEmpty ? nil : resultText
        }

        decodedTokensCount += 1
        currentPosition += 1

        if llama_process(context, LLAMA_PROCESS_TYPE_DECODE, batch) != 0 {
            isDone = true
        }

        return resultText
    }

    public func generate(
        prompt: String,
        maxNewTokens: Int32 = 384,
        onToken: (@Sendable (String) -> Void)? = nil
    ) async throws -> String {
        try startCompletion(prompt: prompt, maxNewTokens: maxNewTokens)

        var accumulated = ""
        while !isDone {
            if Task.isCancelled {
                isDone = true
                break
            }
            if let tokenStr = stepCompletion(), !tokenStr.isEmpty {
                accumulated += tokenStr
                onToken?(tokenStr)
            }
            await Task.yield()
        }
        return accumulated
    }

    private func flushPendingUTF8() -> String? {
        guard !temporaryInvalidCchars.isEmpty else { return nil }
        let finalStr = String(decoding: temporaryInvalidCchars.map { UInt8(bitPattern: $0) }, as: UTF8.self)
        temporaryInvalidCchars.removeAll()
        return finalStr.isEmpty ? nil : finalStr
    }

    private func tokenize(text: String, addBos: Bool) -> [llama_token] {
        guard let vocab else { return [] }
        let utf8Count = text.utf8.count
        let initialCapacity = max(16, utf8Count + (addBos ? 2 : 1))
        var tokens = [llama_token](repeating: 0, count: initialCapacity)

        var tokenCount = tokens.withUnsafeMutableBufferPointer { buf -> Int32 in
            guard let base = buf.baseAddress else { return 0 }
            return llama_tokenize(vocab, text, Int32(utf8Count), base, Int32(buf.count), addBos, true)
        }

        if tokenCount < 0 && tokenCount != Int32.min {
            let needed = Int(-tokenCount)
            tokens = [llama_token](repeating: 0, count: needed)
            tokenCount = tokens.withUnsafeMutableBufferPointer { buf -> Int32 in
                guard let base = buf.baseAddress else { return 0 }
                return llama_tokenize(vocab, text, Int32(utf8Count), base, Int32(buf.count), addBos, true)
            }
        }

        guard tokenCount > 0 else { return [] }
        return Array(tokens.prefix(Int(tokenCount)))
    }

    private func tokenToPiece(token: llama_token) -> [CChar] {
        guard let vocab else { return [] }
        var stackBuffer = [CChar](repeating: 0, count: 32)
        let count = stackBuffer.withUnsafeMutableBufferPointer { buf -> Int32 in
            guard let base = buf.baseAddress else { return 0 }
            return llama_token_to_piece(vocab, token, base, Int32(buf.count), 0, false)
        }

        if count < 0 && count != Int32.min {
            let needed = Int(-count)
            guard needed > 0 else { return [] }
            var heapBuffer = [CChar](repeating: 0, count: needed)
            let actual = heapBuffer.withUnsafeMutableBufferPointer { buf -> Int32 in
                guard let base = buf.baseAddress else { return 0 }
                return llama_token_to_piece(vocab, token, base, Int32(buf.count), 0, false)
            }
            guard actual > 0 else { return [] }
            return Array(heapBuffer.prefix(Int(actual)))
        }

        guard count > 0 else { return [] }
        return Array(stackBuffer.prefix(Int(count)))
    }
}

#else

public final class LlamaContext: @unchecked Sendable {
    public init() {}

    public func close() {}

    public static func validateGGUFFile(atPath path: String) throws -> UInt64 {
        guard FileManager.default.fileExists(atPath: path) else {
            throw LlamaError.modelNotFound(path)
        }
        let attrs = try FileManager.default.attributesOfItem(atPath: path)
        let fileSize = (attrs[.size] as? NSNumber)?.uint64Value ?? 0
        guard fileSize >= 1_000_000 else {
            throw LlamaError.invalidModelFile("File size (\(fileSize) bytes) is too small to be a valid GGUF model.")
        }
        guard let handle = FileHandle(forReadingAtPath: path) else {
            throw LlamaError.invalidModelFile("Unable to open file handle.")
        }
        defer { try? handle.close() }
        let magic = handle.readData(ofLength: 4)
        guard magic == Data([0x47, 0x47, 0x55, 0x46]) else {
            throw LlamaError.invalidModelFile("Missing GGUF header.")
        }
        return fileSize
    }

    public static func createContext(
        path: String,
        contextLength: Int32 = 1536,
        gpuLayers: Int32 = 99
    ) throws -> LlamaContext {
        throw LlamaError.simulatorUnsupported
    }

    public func generate(
        prompt: String,
        maxNewTokens: Int32 = 384,
        onToken: (@Sendable (String) -> Void)? = nil
    ) async throws -> String {
        throw LlamaError.simulatorUnsupported
    }
}

#endif
