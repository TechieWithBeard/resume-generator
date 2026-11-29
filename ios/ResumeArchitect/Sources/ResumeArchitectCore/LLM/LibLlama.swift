import Foundation
import llama

public enum LlamaError: LocalizedError {
    case modelNotFound(String)
    case couldNotLoadModel(String)
    case couldNotInitializeContext
    case contextLimitExceeded

    public var errorDescription: String? {
        switch self {
        case .modelNotFound(let path):
            return "Model file not found at: \(path)"
        case .couldNotLoadModel(let path):
            return "Failed to load model weights from: \(path)"
        case .couldNotInitializeContext:
            return "Failed to initialize llama execution context."
        case .contextLimitExceeded:
            return "Input exceeds maximum model context length."
        }
    }
}

@discardableResult
func llama_batch_add_helper(
    _ batch: OpaquePointer,
    _ id: llama_token,
    _ pos: llama_pos,
    _ seq_id: llama_seq_id,
    _ logits: Bool
) -> Int32 {
    let idx = llama_batch_ext_add_token(batch, seq_id, id)
    if idx < 0 {
        return idx
    }
    var p = pos
    llama_batch_ext_set_pos(batch, idx, &p)
    llama_batch_ext_set_output_logits(batch, idx, logits)
    return idx
}

public final class LlamaContext: @unchecked Sendable {
    private var model: OpaquePointer
    private var context: OpaquePointer
    private var vocab: OpaquePointer
    private var sampling: UnsafeMutablePointer<llama_sampler>
    private var batch: OpaquePointer
    private var tokensList: [llama_token]
    private var temporaryInvalidCchars: [CChar]
    private let lock = NSLock()

    public var isDone: Bool = false
    public var maxTokens: Int32 = 1024
    public var currentPosition: Int32 = 0
    public var decodedTokensCount: Int32 = 0

    public init(model: OpaquePointer, context: OpaquePointer) {
        self.model = model
        self.context = context
        self.tokensList = []
        self.batch = llama_batch_ext_init(context)
        self.temporaryInvalidCchars = []

        let sparams = llama_sampler_chain_default_params()
        self.sampling = llama_sampler_chain_init(sparams)
        llama_sampler_chain_add(self.sampling, llama_sampler_init_temp(0.3))
        llama_sampler_chain_add(self.sampling, llama_sampler_init_dist(42))

        self.vocab = llama_model_get_vocab(model)
    }

    deinit {
        close()
    }

    public func close() {
        lock.lock()
        defer { lock.unlock() }

        if sampling != UnsafeMutablePointer<llama_sampler>(bitPattern: 0) {
            llama_sampler_free(sampling)
        }
        llama_batch_ext_free(batch)
        llama_free(context)
        llama_model_free(model)
        llama_backend_free()
    }

    public static func createContext(
        path: String,
        contextLength: Int32 = 2048,
        gpuLayers: Int32 = 99
    ) throws -> LlamaContext {
        guard FileManager.default.fileExists(atPath: path) else {
            throw LlamaError.modelNotFound(path)
        }

        llama_backend_init()
        var modelParams = llama_model_default_params()

        #if targetEnvironment(simulator)
        modelParams.n_gpu_layers = 0
        #else
        modelParams.n_gpu_layers = gpuLayers
        #endif

        guard let loadedModel = llama_model_load_from_file(path, modelParams) else {
            throw LlamaError.couldNotLoadModel(path)
        }

        let threadCount = max(1, min(8, ProcessInfo.processInfo.processorCount - 1))
        var ctxParams = llama_context_default_params()
        ctxParams.n_ctx = UInt32(contextLength)
        ctxParams.n_threads = Int32(threadCount)
        ctxParams.n_threads_batch = Int32(threadCount)

        guard let loadedCtx = llama_init_from_model(loadedModel, ctxParams) else {
            llama_model_free(loadedModel)
            throw LlamaError.couldNotInitializeContext
        }

        return LlamaContext(model: loadedModel, context: loadedCtx)
    }

    public func getModelDescription() -> String {
        lock.lock()
        defer { lock.unlock() }

        let buffer = UnsafeMutablePointer<Int8>.allocate(capacity: 256)
        buffer.initialize(repeating: 0, count: 256)
        defer { buffer.deallocate() }

        let count = llama_model_desc(model, buffer, 256)
        let bp = UnsafeBufferPointer(start: buffer, count: Int(count))
        return String(decoding: bp.map { UInt8(bitPattern: $0) }, as: UTF8.self)
    }

    public func startCompletion(prompt: String) throws {
        lock.lock()
        defer { lock.unlock() }

        tokensList = tokenize(text: prompt, addBos: true)
        temporaryInvalidCchars.removeAll()
        isDone = false

        let nCtx = Int(llama_n_ctx(context))
        if tokensList.count >= nCtx {
            throw LlamaError.contextLimitExceeded
        }

        llama_batch_ext_clear(batch)
        for (i, token) in tokensList.enumerated() {
            let isLast = (i == tokensList.count - 1)
            _ = llama_batch_add_helper(batch, token, Int32(i), 0, isLast)
        }

        if llama_process(context, LLAMA_PROCESS_TYPE_DECODE, batch) != 0 {
            throw LlamaError.couldNotInitializeContext
        }

        currentPosition = Int32(tokensList.count)
        decodedTokensCount = 0
    }

    public func stepCompletion() -> String? {
        lock.lock()
        defer { lock.unlock() }

        if isDone { return nil }

        let newTokenId = llama_sampler_sample(sampling, context, -1)

        if llama_vocab_is_eog(vocab, newTokenId) || currentPosition >= maxTokens {
            isDone = true
            let finalStr = String(decoding: temporaryInvalidCchars.map { UInt8(bitPattern: $0) }, as: UTF8.self)
            temporaryInvalidCchars.removeAll()
            return finalStr.isEmpty ? nil : finalStr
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
        _ = llama_batch_add_helper(batch, newTokenId, currentPosition, 0, true)

        decodedTokensCount += 1
        currentPosition += 1

        if llama_process(context, LLAMA_PROCESS_TYPE_DECODE, batch) != 0 {
            isDone = true
        }

        return resultText
    }

    public func generate(
        prompt: String,
        maxNewTokens: Int32 = 512,
        onToken: (@Sendable (String) -> Void)? = nil
    ) async throws -> String {
        self.maxTokens = maxNewTokens + Int32(prompt.utf8.count / 3)
        try startCompletion(prompt: prompt)

        var accumulated = ""
        while !isDone {
            if let tokenStr = stepCompletion() {
                if !tokenStr.isEmpty {
                    accumulated += tokenStr
                    onToken?(tokenStr)
                }
            }
            // Yield execution to keep main UI responsive
            await Task.yield()
        }
        return accumulated
    }

    private func tokenize(text: String, addBos: Bool) -> [llama_token] {
        let utf8Count = text.utf8.count
        let nTokens = utf8Count + (addBos ? 1 : 0) + 1
        let tokens = UnsafeMutablePointer<llama_token>.allocate(capacity: nTokens)
        defer { tokens.deallocate() }

        let tokenCount = llama_tokenize(vocab, text, Int32(utf8Count), tokens, Int32(nTokens), addBos, false)
        var result: [llama_token] = []
        for i in 0..<tokenCount {
            result.append(tokens[Int(i)])
        }
        return result
    }

    private func tokenToPiece(token: llama_token) -> [CChar] {
        let buffer = UnsafeMutablePointer<Int8>.allocate(capacity: 16)
        buffer.initialize(repeating: 0, count: 16)
        defer { buffer.deallocate() }

        let nTokens = llama_token_to_piece(vocab, token, buffer, 16, 0, false)
        if nTokens < 0 {
            let needed = Int(-nTokens)
            let dynamicBuffer = UnsafeMutablePointer<Int8>.allocate(capacity: needed)
            dynamicBuffer.initialize(repeating: 0, count: needed)
            defer { dynamicBuffer.deallocate() }

            let actual = llama_token_to_piece(vocab, token, dynamicBuffer, Int32(needed), 0, false)
            let bp = UnsafeBufferPointer(start: dynamicBuffer, count: Int(actual))
            return Array(bp)
        } else {
            let bp = UnsafeBufferPointer(start: buffer, count: Int(nTokens))
            return Array(bp)
        }
    }
}
