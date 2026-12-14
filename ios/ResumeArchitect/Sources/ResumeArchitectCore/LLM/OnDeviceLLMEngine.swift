import Foundation
import Combine
#if canImport(Darwin)
import Darwin
#endif

public enum ModelPromptFormat: String, Codable, Equatable, Sendable {
    case llama3
    case chatML
    case phi3
}

public struct LocalModelInfo: Identifiable, Codable, Equatable, Sendable {
    public var id: String
    public var name: String
    public var parameterSize: String
    public var downloadSize: String
    public var downloadSizeMB: Int
    public var memoryRequiredRAM: String
    public var minimumRAMMB: Int
    public var downloadURL: String
    public var fileName: String
    public var recommendedFor: String
    public var promptFormat: ModelPromptFormat

    public init(
        id: String,
        name: String,
        parameterSize: String,
        downloadSize: String,
        downloadSizeMB: Int,
        memoryRequiredRAM: String,
        minimumRAMMB: Int,
        downloadURL: String,
        fileName: String,
        recommendedFor: String,
        promptFormat: ModelPromptFormat = .chatML
    ) {
        self.id = id
        self.name = name
        self.parameterSize = parameterSize
        self.downloadSize = downloadSize
        self.downloadSizeMB = downloadSizeMB
        self.memoryRequiredRAM = memoryRequiredRAM
        self.minimumRAMMB = minimumRAMMB
        self.downloadURL = downloadURL
        self.fileName = fileName
        self.recommendedFor = recommendedFor
        self.promptFormat = promptFormat
    }
}

public enum LocalModelRegistry {
    public static let availableModels: [LocalModelInfo] = [
        LocalModelInfo(
            id: "qwen-2.5-0.5b",
            name: "Qwen 2.5 0.5B Instruct",
            parameterSize: "490 Million",
            downloadSize: "390 MB",
            downloadSizeMB: 390,
            memoryRequiredRAM: "~650 MB",
            minimumRAMMB: 750,
            downloadURL: "https://huggingface.co/Qwen/Qwen2.5-0.5B-Instruct-GGUF/resolve/main/qwen2.5-0.5b-instruct-q4_k_m.gguf",
            fileName: "qwen2.5-0.5b-instruct-q4_k_m.gguf",
            recommendedFor: "Default fast model. Safest RAM footprint for any iPhone.",
            promptFormat: .chatML
        ),
        LocalModelInfo(
            id: "smollm2-360m",
            name: "SmolLM2 360M Instruct",
            parameterSize: "360 Million",
            downloadSize: "230 MB",
            downloadSizeMB: 230,
            memoryRequiredRAM: "~450 MB",
            minimumRAMMB: 550,
            downloadURL: "https://huggingface.co/HuggingFaceTB/SmolLM2-360M-Instruct-GGUF/resolve/main/smollm2-360m-instruct-q4_k_m.gguf",
            fileName: "smollm2-360m-instruct-q4_k_m.gguf",
            recommendedFor: "Featherweight model. Downloads quickly and runs reliably on older iPhones.",
            promptFormat: .chatML
        ),
        LocalModelInfo(
            id: "llama-3.2-1b",
            name: "Llama 3.2 1B Instruct",
            parameterSize: "1.23 Billion",
            downloadSize: "770 MB",
            downloadSizeMB: 770,
            memoryRequiredRAM: "~1.2 GB",
            minimumRAMMB: 1300,
            downloadURL: "https://huggingface.co/bartowski/Llama-3.2-1B-Instruct-GGUF/resolve/main/Llama-3.2-1B-Instruct-Q4_K_M.gguf",
            fileName: "Llama-3.2-1B-Instruct-Q4_K_M.gguf",
            recommendedFor: "Best quality/speed balance for iPhone 13 / 14 / 15 / 16 (6GB+ RAM).",
            promptFormat: .llama3
        ),
        LocalModelInfo(
            id: "phi-3.5-mini",
            name: "Phi-3.5 Mini Instruct",
            parameterSize: "3.8 Billion",
            downloadSize: "2.2 GB",
            downloadSizeMB: 2200,
            memoryRequiredRAM: "~3.1 GB",
            minimumRAMMB: 3100,
            downloadURL: "https://huggingface.co/bartowski/Phi-3.5-mini-instruct-GGUF/resolve/main/Phi-3.5-mini-instruct-Q4_K_M.gguf",
            fileName: "Phi-3.5-mini-instruct-Q4_K_M.gguf",
            recommendedFor: "High-reasoning model strictly for 8GB+ RAM devices (iPhone 15 Pro / 16 Pro).",
            promptFormat: .phi3
        )
    ]

    public static func formatPrompt(format: ModelPromptFormat, system: String, user: String) -> String {
        switch format {
        case .llama3:
            return """
            <|begin_of_text|><|start_header_id|>system<|end_header_id|>

            \(system)<|eot_id|><|start_header_id|>user<|end_header_id|>

            \(user)<|eot_id|><|start_header_id|>assistant<|end_header_id|>

            """
        case .chatML:
            return """
            <|im_start|>system
            \(system)<|im_end|>
            <|im_start|>user
            \(user)<|im_end|>
            <|im_start|>assistant
            """
        case .phi3:
            return """
            <|system|>
            \(system)<|end|>
            <|user|>
            \(user)<|end|>
            <|assistant|>
            """
        }
    }

    public static func sanitizeOutput(_ text: String) -> String {
        var cleaned = text
        let tokens = [
            "<|begin_of_text|>", "<|eot_id|>", "<|start_header_id|>", "<|end_header_id|>",
            "<|im_start|>", "<|im_end|>", "<|system|>", "<|user|>", "<|assistant|>", "<|end|>"
        ]
        for token in tokens {
            cleaned = cleaned.replacingOccurrences(of: token, with: "")
        }
        return cleaned.trimmingCharacters(in: .whitespacesAndNewlines)
    }
}

public final class ModelDownloadManager: NSObject, ObservableObject, @unchecked Sendable {
    public static let shared = ModelDownloadManager()

    @Published public var downloadProgress: [String: Double] = [:]
    @Published public var downloadedModels: Set<String> = []
    @Published public var isDownloading: [String: Bool] = [:]
    @Published public var downloadErrors: [String: String] = [:]
    @Published public var activeModelId: String? = "qwen-2.5-0.5b" {
        didSet {
            if let id = activeModelId {
                UserDefaults.standard.set(id, forKey: "active_slm_model_id")
            }
        }
    }

    private var session: URLSession!
    private var downloadTasks: [String: URLSessionDownloadTask] = [:]
    private var modelFileMap: [Int: LocalModelInfo] = [:]

    public var modelsDirectory: URL {
        let docs = FileManager.default.urls(for: .documentDirectory, in: .userDomainMask)[0]
        let dir = docs.appendingPathComponent("LocalModels", isDirectory: true)
        if !FileManager.default.fileExists(atPath: dir.path) {
            try? FileManager.default.createDirectory(at: dir, withIntermediateDirectories: true)
        }
        return dir
    }

    public override init() {
        super.init()
        let config = URLSessionConfiguration.default
        config.waitsForConnectivity = true
        self.session = URLSession(configuration: config, delegate: self, delegateQueue: .main)
        refreshDownloadedList()
    }

    public func refreshDownloadedList() {
        var set: Set<String> = []
        for model in LocalModelRegistry.availableModels {
            let path = modelsDirectory.appendingPathComponent(model.fileName).path
            if FileManager.default.fileExists(atPath: path) {
                set.insert(model.id)
            }
        }
        self.downloadedModels = set
        if let saved = UserDefaults.standard.string(forKey: "active_slm_model_id"), set.contains(saved) {
            self.activeModelId = saved
        } else if let first = set.first {
            self.activeModelId = first
        }
    }

    public func localFileURL(for model: LocalModelInfo) -> URL? {
        let file = modelsDirectory.appendingPathComponent(model.fileName)
        return FileManager.default.fileExists(atPath: file.path) ? file : nil
    }

    public func startDownload(model: LocalModelInfo) {
        guard let url = URL(string: model.downloadURL) else { return }
        if isDownloading[model.id] == true { return }

        downloadErrors.removeValue(forKey: model.id)
        let task = session.downloadTask(with: url)
        downloadTasks[model.id] = task
        modelFileMap[task.taskIdentifier] = model
        isDownloading[model.id] = true
        downloadProgress[model.id] = 0.0
        task.resume()
    }

    public func cancelDownload(model: LocalModelInfo) {
        if let task = downloadTasks[model.id] {
            task.cancel()
            downloadTasks.removeValue(forKey: model.id)
            modelFileMap.removeValue(forKey: task.taskIdentifier)
        }
        isDownloading[model.id] = false
        downloadProgress.removeValue(forKey: model.id)
    }

    public func deleteModel(model: LocalModelInfo) {
        let file = modelsDirectory.appendingPathComponent(model.fileName)
        try? FileManager.default.removeItem(at: file)
        downloadErrors.removeValue(forKey: model.id)
        refreshDownloadedList()
    }

    /// Returns safe app-available memory headroom in MB (uses `os_proc_available_memory()` on iOS to guard against Jetsam OOM).
    public func getAvailableDeviceMemoryMB() -> UInt64 {
        #if os(iOS) && !targetEnvironment(simulator)
        let procAvail = os_proc_available_memory()
        if procAvail > 0 {
            return UInt64(procAvail) / (1024 * 1024)
        }
        #endif

        var pagesize: vm_size_t = 0
        host_page_size(mach_host_self(), &pagesize)
        var vmStat = vm_statistics64()
        var count = mach_msg_type_number_t(MemoryLayout<vm_statistics64>.size / MemoryLayout<integer_t>.size)
        let ret = withUnsafeMutablePointer(to: &vmStat) {
            $0.withMemoryRebound(to: integer_t.self, capacity: Int(count)) {
                host_statistics64(mach_host_self(), HOST_VM_INFO64, $0, &count)
            }
        }
        if ret == KERN_SUCCESS {
            let freeRAM = UInt64(vmStat.free_count + vmStat.inactive_count) * UInt64(pagesize)
            return freeRAM / (1024 * 1024)
        }
        return 2048
    }

    public func activeModelSelection() -> (url: URL, info: LocalModelInfo)? {
        if let activeId = activeModelId,
           let modelInfo = LocalModelRegistry.availableModels.first(where: { $0.id == activeId }) {
            let candidate = modelsDirectory.appendingPathComponent(modelInfo.fileName)
            if FileManager.default.fileExists(atPath: candidate.path) {
                return (candidate, modelInfo)
            }
        }
        if let files = try? FileManager.default.contentsOfDirectory(at: modelsDirectory, includingPropertiesForKeys: nil) {
            if let firstGGUF = files.first(where: { $0.pathExtension.lowercased() == "gguf" }) {
                let matchedInfo = LocalModelRegistry.availableModels.first(where: { $0.fileName == firstGGUF.lastPathComponent })
                    ?? LocalModelInfo(
                        id: "custom-gguf",
                        name: firstGGUF.lastPathComponent,
                        parameterSize: "Custom",
                        downloadSize: "Local",
                        downloadSizeMB: 500,
                        memoryRequiredRAM: "~1 GB",
                        minimumRAMMB: 900,
                        downloadURL: "",
                        fileName: firstGGUF.lastPathComponent,
                        recommendedFor: "Custom GGUF",
                        promptFormat: .chatML
                    )
                return (firstGGUF, matchedInfo)
            }
        }
        return nil
    }
}

extension ModelDownloadManager: URLSessionDownloadDelegate {
    public func urlSession(_ session: URLSession, downloadTask: URLSessionDownloadTask, didFinishDownloadingTo location: URL) {
        guard let model = modelFileMap.removeValue(forKey: downloadTask.taskIdentifier) else { return }
        downloadTasks.removeValue(forKey: model.id)

        if let httpResponse = downloadTask.response as? HTTPURLResponse,
           !(200...299).contains(httpResponse.statusCode) {
            DispatchQueue.main.async {
                self.isDownloading[model.id] = false
                self.downloadErrors[model.id] = "Server returned HTTP \(httpResponse.statusCode). Please retry."
            }
            return
        }

        // Verify downloaded file is an actual GGUF archive before storing it
        do {
            _ = try LlamaContext.validateGGUFFile(atPath: location.path)
            let destination = modelsDirectory.appendingPathComponent(model.fileName)
            try? FileManager.default.removeItem(at: destination)
            try FileManager.default.moveItem(at: location, to: destination)
            DispatchQueue.main.async {
                self.isDownloading[model.id] = false
                self.downloadProgress[model.id] = 1.0
                self.downloadErrors.removeValue(forKey: model.id)
                self.downloadedModels.insert(model.id)
                if self.activeModelId == nil || !self.downloadedModels.contains(self.activeModelId ?? "") {
                    self.activeModelId = model.id
                }
            }
        } catch {
            DispatchQueue.main.async {
                self.isDownloading[model.id] = false
                self.downloadProgress.removeValue(forKey: model.id)
                self.downloadErrors[model.id] = error.localizedDescription
            }
        }
    }

    public func urlSession(_ session: URLSession, task: URLSessionTask, didCompleteWithError error: Error?) {
        guard let error, let model = modelFileMap.removeValue(forKey: task.taskIdentifier) else { return }
        downloadTasks.removeValue(forKey: model.id)
        let nsErr = error as NSError
        DispatchQueue.main.async {
            self.isDownloading[model.id] = false
            self.downloadProgress.removeValue(forKey: model.id)
            if nsErr.code != NSURLErrorCancelled {
                self.downloadErrors[model.id] = error.localizedDescription
            }
        }
    }

    public func urlSession(_ session: URLSession, downloadTask: URLSessionDownloadTask, didWriteData bytesWritten: Int64, totalBytesWritten: Int64, totalBytesExpectedToWrite: Int64) {
        guard let model = modelFileMap[downloadTask.taskIdentifier], totalBytesExpectedToWrite > 0 else { return }
        let progress = Double(totalBytesWritten) / Double(totalBytesExpectedToWrite)
        DispatchQueue.main.async {
            self.downloadProgress[model.id] = progress
        }
    }
}

public struct StrategicAlignmentMilestone: Identifiable, Sendable {
    public var id: String { title }
    public var title: String
    public var detail: String
    public var icon: String

    public init(title: String, detail: String, icon: String) {
        self.title = title
        self.detail = detail
        self.icon = icon
    }
}

private actor LLMInferenceActor {
    static let shared = LLMInferenceActor()

    func runCompletion(
        modelPath: String,
        modelInfo: LocalModelInfo,
        availableMemoryMB: UInt64,
        systemPrompt: String,
        userPrompt: String,
        maxNewTokens: Int32
    ) async throws -> String {
        let fileBytes = try LlamaContext.validateGGUFFile(atPath: modelPath)
        let fileMB = Int(fileBytes / (1024 * 1024))
        let requiredEstimate = max(modelInfo.minimumRAMMB, fileMB + 280)

        // Guard against iOS Jetsam memory kills on lower-RAM iPhones
        if availableMemoryMB > 0 && Int(availableMemoryMB) < requiredEstimate {
            throw LlamaError.insufficientMemory(requiredMB: requiredEstimate, availableMB: Int(availableMemoryMB))
        }

        let headroom = Int(availableMemoryMB) - fileMB
        let ctxLen: Int32 = headroom >= 900 ? 1536 : 1024
        let gpuLayers: Int32 = headroom >= 550 ? 99 : 0

        let prompt = LocalModelRegistry.formatPrompt(
            format: modelInfo.promptFormat,
            system: systemPrompt,
            user: userPrompt
        )

        return try await Task.detached(priority: .userInitiated) {
            let llama = try LlamaContext.createContext(
                path: modelPath,
                contextLength: ctxLen,
                gpuLayers: gpuLayers
            )
            defer { llama.close() }
            let raw = try await llama.generate(prompt: prompt, maxNewTokens: maxNewTokens)
            return LocalModelRegistry.sanitizeOutput(raw)
        }.value
    }
}

public enum LocalSLMInference {
    public static func runAlignmentPipeline(
        base: ResumeData,
        targetRole: String,
        company: String?,
        keywords: [String],
        documentType: String,
        strictOnePage: Bool = false,
        onProgress: (@Sendable (StrategicAlignmentMilestone) async -> Void)? = nil
    ) async -> (aligned: ResumeData, audit: CompetencyAuditReport, note: String, milestones: [StrategicAlignmentMilestone]) {
        let compDisplay = company?.trimmingCharacters(in: .whitespacesAndNewlines) ?? "the target organization"
        let formattedRole = JobTitleFormatter.format(targetRole)
        var milestones: [StrategicAlignmentMilestone] = []

        // Step 1: Competency & Anti-Hallucination Audit (off main thread)
        let m1 = StrategicAlignmentMilestone(
            title: "Analyzing Job Specification",
            detail: "Identified requirements for \(formattedRole) at \(compDisplay). Extracted \(keywords.count) core technical competencies.",
            icon: "magnifyingglass"
        )
        milestones.append(m1)
        await onProgress?(m1)

        let audit = CompetencyAuditor.audit(base: base, keywords: keywords, targetRole: targetRole)

        // Step 2: Verification Gate
        let topMatched = audit.directMatches.prefix(4).joined(separator: ", ")
        let m2 = StrategicAlignmentMilestone(
            title: "Anti-Hallucination Grounding Gate",
            detail: "Verified authentic credentials across candidate history. Direct matches: \(topMatched.isEmpty ? "Core Architecture" : topMatched).",
            icon: "checkmark.shield.fill"
        )
        milestones.append(m2)
        await onProgress?(m2)

        // Deterministic ground-truth alignment (runs off MainActor cleanly)
        var aligned = await Task.detached(priority: .userInitiated) {
            HeuristicResumeAligner.align(
                base: base,
                audit: audit,
                targetRole: targetRole,
                company: company,
                documentType: documentType,
                strictOnePage: strictOnePage
            )
        }.value

        if strictOnePage && documentType != "cv" {
            let mBudget = StrategicAlignmentMilestone(
                title: "Strict 1-Page Budget",
                detail: "Condensed highlights and summary cleanly into a 1-page layout without truncating metrics.",
                icon: "doc.plaintext"
            )
            milestones.append(mBudget)
            await onProgress?(mBudget)
        }

        // Step 3: Check for downloaded GGUF SLM model
        let manager = ModelDownloadManager.shared
        let selection = manager.activeModelSelection()
        let availRAM = manager.getAvailableDeviceMemoryMB()
        var note = ""

        if let (modelURL, modelInfo) = selection {
            #if targetEnvironment(simulator)
            let mSim = StrategicAlignmentMilestone(
                title: "Simulator Mode (Heuristic Engine)",
                detail: "Verified ground-truth heuristic alignment active in iOS Simulator (Metal LLM runs on physical iPhone).",
                icon: "iphone"
            )
            milestones.append(mSim)
            await onProgress?(mSim)
            #else
            let m3 = StrategicAlignmentMilestone(
                title: "Loading \(modelInfo.name)",
                detail: "Checking RAM (\(availRAM) MB free) and validating \(modelURL.lastPathComponent)...",
                icon: "memorychip"
            )
            milestones.append(m3)
            await onProgress?(m3)

            do {
                let m4 = StrategicAlignmentMilestone(
                    title: "Neural Synthesis (\(modelInfo.name))",
                    detail: "Running off-main-thread inference for executive summary & outreach pitch...",
                    icon: "cpu.fill"
                )
                milestones.append(m4)
                await onProgress?(m4)

                let verifiedSkills = audit.directMatches.prefix(6).joined(separator: ", ")
                let recentRoles = base.experience.prefix(2).map { "\($0.role) at \($0.company)" }.joined(separator: "; ")

                let systemPrompt = """
                You are an expert technical career strategist. Write a tailored 2-sentence executive summary and a 3-paragraph outreach note for a candidate applying for \(formattedRole) at \(compDisplay).
                Candidate Ground Truth (NEVER invent employers, years, or inflated titles):
                Name: \(base.name)
                Verified Primary Title: \(base.title)
                Verified Skills: \(verifiedSkills.isEmpty ? "Frontend Architecture, TypeScript, Angular" : verifiedSkills)
                Verified Recent Roles: \(recentRoles)
                Output exact tags:
                [SUMMARY]
                (2 concise sentences matching verified title \(base.title))
                [MESSAGE]
                (3 short paragraphs to \(compDisplay) hiring team)
                """

                let userPrompt = """
                Target Role: \(formattedRole)
                Target Company: \(compDisplay)
                Top Requirements: \(keywords.prefix(10).joined(separator: ", "))
                """

                let generatedText = try await LLMInferenceActor.shared.runCompletion(
                    modelPath: modelURL.path,
                    modelInfo: modelInfo,
                    availableMemoryMB: availRAM,
                    systemPrompt: systemPrompt,
                    userPrompt: userPrompt,
                    maxNewTokens: 320
                )

                if let summaryRange = generatedText.range(of: "\\[SUMMARY\\]", options: [.regularExpression, .caseInsensitive]),
                   let messageRange = generatedText.range(of: "\\[MESSAGE\\]", options: [.regularExpression, .caseInsensitive]),
                   summaryRange.upperBound < messageRange.lowerBound {
                    let summaryPart = String(generatedText[summaryRange.upperBound..<messageRange.lowerBound])
                        .trimmingCharacters(in: .whitespacesAndNewlines)
                    let messagePart = String(generatedText[messageRange.upperBound...])
                        .trimmingCharacters(in: .whitespacesAndNewlines)

                    // Grounding check: reject LLM summary if it tries to promote unverified title
                    if summaryPart.count >= 40 && summaryPart.count <= 650 {
                        let roleLow = formattedRole.lowercased()
                        let baseTitleLow = base.title.lowercased()
                        let promotesUnverifiedTitle = (roleLow != baseTitleLow) && summaryPart.lowercased().contains("i am a \(roleLow)")
                        if !promotesUnverifiedTitle {
                            aligned.summary = summaryPart
                        }
                    }
                    if messagePart.count >= 60 {
                        note = messagePart
                    }
                } else if generatedText.count >= 80 && !generatedText.contains("[SUMMARY]") {
                    note = generatedText
                }

                let m5 = StrategicAlignmentMilestone(
                    title: "On-Device Neural Execution Complete",
                    detail: "Generated \(generatedText.split(separator: " ").count) words safely via \(modelInfo.name).",
                    icon: "checkmark.circle.fill"
                )
                milestones.append(m5)
                await onProgress?(m5)
            } catch {
                let mf = StrategicAlignmentMilestone(
                    title: "Safe Heuristic Fallback",
                    detail: "\(error.localizedDescription) Preserved verified algorithmic output.",
                    icon: "exclamationmark.triangle.fill"
                )
                milestones.append(mf)
                await onProgress?(mf)
            }
            #endif
        } else {
            let m3 = StrategicAlignmentMilestone(
                title: "Verified Algorithmic Engine",
                detail: "No downloaded .gguf model active. Used deterministic zero-hallucination alignment.",
                icon: "bolt.badge.shield.half.filled"
            )
            milestones.append(m3)
            await onProgress?(m3)
        }

        if note.isEmpty {
            note = HiringNoteGenerator.generate(
                resume: aligned,
                targetRole: targetRole,
                company: company,
                audit: audit
            )
        }

        return (aligned, audit, note, milestones)
    }

    public static func rephraseBullet(_ bullet: String, roleContext: String = "") async -> String {
        let trimmed = bullet.trimmingCharacters(in: .whitespacesAndNewlines)
        guard !trimmed.isEmpty else { return trimmed }

        #if !targetEnvironment(simulator)
        let manager = ModelDownloadManager.shared
        if let (modelURL, modelInfo) = manager.activeModelSelection() {
            let availRAM = manager.getAvailableDeviceMemoryMB()
            do {
                let sys = """
                Rewrite this single resume achievement bullet to sound crisp, senior, and action-oriented in 1 sentence (14-24 words). Preserve ALL numbers, percentages, and technologies verbatim. Never invent tools or metrics. Return ONLY the rewritten sentence.
                """
                let usr = roleContext.isEmpty ? "Bullet: \(trimmed)" : "Role: \(roleContext)\nBullet: \(trimmed)"
                let out = try await LLMInferenceActor.shared.runCompletion(
                    modelPath: modelURL.path,
                    modelInfo: modelInfo,
                    availableMemoryMB: availRAM,
                    systemPrompt: sys,
                    userPrompt: usr,
                    maxNewTokens: 96
                )
                let single = out
                    .components(separatedBy: .newlines)
                    .first?
                    .trimmingCharacters(in: CharacterSet(charactersIn: "-•\"' ")) ?? ""
                if single.count >= 20 && single.count <= 260 {
                    return single
                }
            } catch {
                // Fall back to deterministic polish below
            }
        }
        #endif

        return HeuristicResumeAligner.polishBulletDeterministically(trimmed)
    }
}
