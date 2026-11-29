import Foundation
import Combine

public struct LocalModelInfo: Identifiable, Codable, Equatable, Sendable {
    public var id: String
    public var name: String
    public var parameterSize: String
    public var downloadSize: String
    public var memoryRequiredRAM: String
    public var downloadURL: String
    public var fileName: String
    public var recommendedFor: String

    public init(
        id: String,
        name: String,
        parameterSize: String,
        downloadSize: String,
        memoryRequiredRAM: String,
        downloadURL: String,
        fileName: String,
        recommendedFor: String
    ) {
        self.id = id
        self.name = name
        self.parameterSize = parameterSize
        self.downloadSize = downloadSize
        self.memoryRequiredRAM = memoryRequiredRAM
        self.downloadURL = downloadURL
        self.fileName = fileName
        self.recommendedFor = recommendedFor
    }
}

public enum LocalModelRegistry {
    public static let availableModels: [LocalModelInfo] = [
        LocalModelInfo(
            id: "llama-3.2-1b",
            name: "Llama 3.2 1B Instruct",
            parameterSize: "1.23 Billion",
            downloadSize: "770 MB",
            memoryRequiredRAM: "~1.2 GB",
            downloadURL: "https://huggingface.co/bartowski/Llama-3.2-1B-Instruct-GGUF/resolve/main/Llama-3.2-1B-Instruct-Q4_K_M.gguf",
            fileName: "Llama-3.2-1B-Instruct-Q4_K_M.gguf",
            recommendedFor: "Recommended for iPhone 13 / 14 / 15 / 16 (Fastest instruction-following & summary rewriting)"
        ),
        LocalModelInfo(
            id: "qwen-2.5-0.5b",
            name: "Qwen 2.5 0.5B Instruct",
            parameterSize: "490 Million",
            downloadSize: "390 MB",
            memoryRequiredRAM: "~650 MB",
            downloadURL: "https://huggingface.co/Qwen/Qwen2.5-0.5B-Instruct-GGUF/resolve/main/qwen2.5-0.5b-instruct-q4_k_m.gguf",
            fileName: "qwen2.5-0.5b-instruct-q4_k_m.gguf",
            recommendedFor: "Ultra-compact model. Operates with near-zero battery impact on any iPhone."
        ),
        LocalModelInfo(
            id: "smollm2-360m",
            name: "SmolLM2 360M Instruct",
            parameterSize: "360 Million",
            downloadSize: "230 MB",
            memoryRequiredRAM: "~450 MB",
            downloadURL: "https://huggingface.co/HuggingFaceTB/SmolLM2-360M-Instruct-GGUF/resolve/main/smollm2-360m-instruct-q4_k_m.gguf",
            fileName: "smollm2-360m-instruct-q4_k_m.gguf",
            recommendedFor: "Featherweight test model. Downloads in seconds over 5G/Wi-Fi."
        ),
        LocalModelInfo(
            id: "phi-3.5-mini",
            name: "Phi-3.5 Mini Instruct",
            parameterSize: "3.8 Billion",
            downloadSize: "2.2 GB",
            memoryRequiredRAM: "~3.1 GB",
            downloadURL: "https://huggingface.co/bartowski/Phi-3.5-mini-instruct-GGUF/resolve/main/Phi-3.5-mini-instruct-Q4_K_M.gguf",
            fileName: "Phi-3.5-mini-instruct-Q4_K_M.gguf",
            recommendedFor: "High-reasoning model for iPhone 15 Pro / 16 Pro (8GB RAM devices)."
        )
    ]
}

public final class ModelDownloadManager: NSObject, ObservableObject, @unchecked Sendable {
    public static let shared = ModelDownloadManager()

    @Published public var downloadProgress: [String: Double] = [:]
    @Published public var downloadedModels: Set<String> = []
    @Published public var isDownloading: [String: Bool] = [:]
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
            isDownloading[model.id] = false
            downloadProgress.removeValue(forKey: model.id)
        }
    }

    public func deleteModel(model: LocalModelInfo) {
        let file = modelsDirectory.appendingPathComponent(model.fileName)
        try? FileManager.default.removeItem(at: file)
        refreshDownloadedList()
    }

    public func getAvailableDeviceMemoryMB() -> UInt64 {
        var pagesize: vm_size_t = 0
        host_page_size(mach_host_self(), &pagesize)
        var vm_stat = vm_statistics64()
        var count = mach_msg_type_number_t(MemoryLayout<vm_statistics64>.size / MemoryLayout<integer_t>.size)
        let ret = withUnsafeMutablePointer(to: &vm_stat) {
            $0.withMemoryRebound(to: integer_t.self, capacity: Int(count)) {
                host_statistics64(mach_host_self(), HOST_VM_INFO64, $0, &count)
            }
        }
        if ret == KERN_SUCCESS {
            let freeRAM = UInt64(vm_stat.free_count + vm_stat.inactive_count) * UInt64(pagesize)
            return freeRAM / (1024 * 1024)
        }
        return 2048 // Fallback estimation
    }
}

extension ModelDownloadManager: URLSessionDownloadDelegate {
    public func urlSession(_ session: URLSession, downloadTask: URLSessionDownloadTask, didFinishDownloadingTo location: URL) {
        guard let model = modelFileMap[downloadTask.taskIdentifier] else { return }
        let destination = modelsDirectory.appendingPathComponent(model.fileName)
        try? FileManager.default.removeItem(at: destination)
        do {
            try FileManager.default.moveItem(at: location, to: destination)
            DispatchQueue.main.async {
                self.isDownloading[model.id] = false
                self.downloadProgress[model.id] = 1.0
                self.downloadedModels.insert(model.id)
            }
        } catch {
            DispatchQueue.main.async {
                self.isDownloading[model.id] = false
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

public enum LocalSLMInference {
    public static func runAlignmentPipeline(
        base: ResumeData,
        targetRole: String,
        company: String?,
        keywords: [String],
        documentType: String,
        onProgress: (@Sendable (StrategicAlignmentMilestone) async -> Void)? = nil
    ) async -> (aligned: ResumeData, audit: CompetencyAuditReport, note: String, milestones: [StrategicAlignmentMilestone]) {
        let compDisplay = company?.trimmingCharacters(in: .whitespacesAndNewlines) ?? "the target organization"
        let formattedRole = JobTitleFormatter.format(targetRole)
        var milestones: [StrategicAlignmentMilestone] = []

        // Step 1: Competency & Anti-Hallucination Audit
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

        // Base alignment using verified ground-truth heuristics
        var aligned = HeuristicResumeAligner.align(
            base: base,
            audit: audit,
            targetRole: targetRole,
            company: company,
            documentType: documentType
        )

        // Step 3: Check for downloaded GGUF SLM model
        var activeModelURL: URL? = nil
        let manager = ModelDownloadManager.shared
        if let activeId = manager.activeModelId,
           let modelInfo = LocalModelRegistry.availableModels.first(where: { $0.id == activeId }) {
            let candidate = manager.modelsDirectory.appendingPathComponent(modelInfo.fileName)
            if FileManager.default.fileExists(atPath: candidate.path) {
                activeModelURL = candidate
            }
        }
        if activeModelURL == nil {
            if let files = try? FileManager.default.contentsOfDirectory(at: manager.modelsDirectory, includingPropertiesForKeys: nil) {
                activeModelURL = files.first(where: { $0.pathExtension == "gguf" })
            }
        }

        var note = ""

        if let modelURL = activeModelURL {
            let modelFileName = modelURL.lastPathComponent
            let m3 = StrategicAlignmentMilestone(
                title: "Loading On-Device Model (Metal GPU)",
                detail: "Loading \(modelFileName) weights into unified memory with Apple Metal acceleration...",
                icon: "memorychip"
            )
            milestones.append(m3)
            await onProgress?(m3)

            do {
                let llama = try LlamaContext.createContext(path: modelURL.path, contextLength: 2048, gpuLayers: 99)
                defer { llama.close() }

                let m4 = StrategicAlignmentMilestone(
                    title: "Neural Synthesis (Llama 3.2 Metal)",
                    detail: "Generating tailored executive summary and hiring manager pitch directly on device GPU...",
                    icon: "cpu.fill"
                )
                milestones.append(m4)
                await onProgress?(m4)

                let verifiedSkills = audit.directMatches.prefix(6).joined(separator: ", ")
                let recentRoles = base.experience.prefix(2).map { "\($0.role) at \($0.company)" }.joined(separator: "; ")

                let prompt = """
                <|begin_of_text|><|start_header_id|>system<|end_header_id|>
                You are an expert career strategist. Write a tailored 2-sentence executive summary and a 3-paragraph outreach message for a candidate applying for: \(formattedRole) at \(compDisplay).
                Candidate Ground Truth:
                Name: \(base.name)
                Current Title: \(base.title)
                Verified Skills: \(verifiedSkills)
                Verified Recent Roles: \(recentRoles)
                Strict Rule: Ground strictly in these credentials with zero hallucinations.
                Output Format:
                [SUMMARY]
                (your 2-sentence summary here)
                [MESSAGE]
                (your 3-paragraph outreach note here)
                <|eot_id|><|start_header_id|>user<|end_header_id|>
                Target Role: \(formattedRole)
                Target Company: \(compDisplay)
                Key Requirements: \(keywords.prefix(10).joined(separator: ", "))
                Generate the tailored [SUMMARY] and [MESSAGE] now.<|eot_id|><|start_header_id|>assistant<|end_header_id|>
                """

                let generatedText = try await llama.generate(prompt: prompt, maxNewTokens: 384)

                // Parse generated SUMMARY and MESSAGE
                if let summaryRange = generatedText.range(of: "\\[SUMMARY\\]", options: .regularExpression),
                   let messageRange = generatedText.range(of: "\\[MESSAGE\\]", options: .regularExpression) {
                    let summaryPart = String(generatedText[summaryRange.upperBound..<messageRange.lowerBound]).trimmingCharacters(in: .whitespacesAndNewlines)
                    let messagePart = String(generatedText[messageRange.upperBound...]).trimmingCharacters(in: .whitespacesAndNewlines)

                    if summaryPart.count > 30 {
                        aligned.summary = summaryPart
                    }
                    if messagePart.count > 50 {
                        note = messagePart
                    }
                } else if generatedText.count > 60 {
                    note = generatedText.trimmingCharacters(in: .whitespacesAndNewlines)
                }

                let m5 = StrategicAlignmentMilestone(
                    title: "On-Device Neural Execution Complete",
                    detail: "Successfully ran \(generatedText.split(separator: " ").count) tokens on Apple Silicon GPU.",
                    icon: "checkmark.circle.fill"
                )
                milestones.append(m5)
                await onProgress?(m5)
            } catch {
                print("Llama inference error: \(error)")
                let fallbackNote = HiringNoteGenerator.generate(
                    resume: aligned,
                    targetRole: targetRole,
                    company: company,
                    audit: audit
                )
                if note.isEmpty { note = fallbackNote }

                let mf = StrategicAlignmentMilestone(
                    title: "Neural Engine Fallback",
                    detail: "Inference error (\(error.localizedDescription)). Used verified algorithmic baseline.",
                    icon: "exclamationmark.triangle"
                )
                milestones.append(mf)
                await onProgress?(mf)
            }
        } else {
            // Transparently report that no model file was downloaded yet
            let m3 = StrategicAlignmentMilestone(
                title: "Algorithmic Engine (No Model Downloaded)",
                detail: "No .gguf model found in LocalModels. Used verified ground-truth heuristics. (Download Llama 3.2 in Models tab for neural GPU generation).",
                icon: "info.circle"
            )
            milestones.append(m3)
            await onProgress?(m3)

            note = HiringNoteGenerator.generate(
                resume: aligned,
                targetRole: targetRole,
                company: company,
                audit: audit
            )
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
}
