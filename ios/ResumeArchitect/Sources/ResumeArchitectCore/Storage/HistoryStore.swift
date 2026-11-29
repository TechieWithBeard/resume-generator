import Foundation
import Combine

@MainActor
public final class HistoryStore: ObservableObject {
    public static let shared = HistoryStore()

    @Published public var items: [GenerationHistoryItem] = []

    private var storageURL: URL {
        let appSupport = FileManager.default.urls(for: .applicationSupportDirectory, in: .userDomainMask)[0]
        let dir = appSupport.appendingPathComponent("ResumeArchitect", isDirectory: true)
        if !FileManager.default.fileExists(atPath: dir.path) {
            try? FileManager.default.createDirectory(at: dir, withIntermediateDirectories: true)
        }
        return dir.appendingPathComponent("resume_history.json")
    }

    public init() {
        loadHistory()
    }

    public func loadHistory() {
        guard let data = try? Data(contentsOf: storageURL),
              let list = try? JSONDecoder().decode([GenerationHistoryItem].self, from: data) else {
            self.items = []
            return
        }
        self.items = list
    }

    public func addEntry(
        company: String,
        role: String,
        documentType: String,
        resumeData: ResumeData,
        renderedHtml: String,
        score: Int,
        hiringNote: String? = nil
    ) {
        let formatter = DateFormatter()
        formatter.dateStyle = .medium
        formatter.timeStyle = .short
        let timestamp = formatter.string(from: Date())

        let entry = GenerationHistoryItem(
            timestamp: timestamp,
            company: company,
            role: role,
            documentType: documentType,
            resumeData: resumeData,
            renderedHtml: renderedHtml,
            score: score,
            hiringNote: hiringNote
        )

        self.items.insert(entry, at: 0)
        persist()
    }

    public func removeEntry(id: String) {
        self.items.removeAll { $0.id == id }
        persist()
    }

    public func clearAll() {
        self.items.removeAll()
        persist()
    }

    private func persist() {
        if let data = try? JSONEncoder().encode(self.items) {
            try? data.write(to: storageURL, options: .atomic)
        }
    }
}
