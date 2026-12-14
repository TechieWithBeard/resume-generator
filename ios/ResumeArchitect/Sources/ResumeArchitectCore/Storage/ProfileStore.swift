import Foundation
import Combine

@MainActor
public final class ProfileStore: ObservableObject {
    public static let shared = ProfileStore()

    @Published public var currentProfile: ResumeData

    private var storageURL: URL {
        let appSupport = FileManager.default.urls(for: .applicationSupportDirectory, in: .userDomainMask)[0]
        let dir = appSupport.appendingPathComponent("ResumeArchitect", isDirectory: true)
        if !FileManager.default.fileExists(atPath: dir.path) {
            try? FileManager.default.createDirectory(at: dir, withIntermediateDirectories: true)
        }
        return dir.appendingPathComponent("my_resume.json")
    }

    public init() {
        self.currentProfile = Self.loadInitialProfile()
    }

    private static func loadInitialProfile() -> ResumeData {
        let appSupport = FileManager.default.urls(for: .applicationSupportDirectory, in: .userDomainMask)[0]
        let customFile = appSupport.appendingPathComponent("ResumeArchitect/my_resume.json")

        // 1. Try local user edits in Application Support
        if let data = try? Data(contentsOf: customFile),
           let saved = try? JSONDecoder().decode(ResumeData.self, from: data) {
            return saved
        }

        // 2. Try bundled default base resume
        #if SWIFT_PACKAGE
        if let bundleURL = Bundle.module.url(forResource: "default_base_resume", withExtension: "json"),
           let data = try? Data(contentsOf: bundleURL),
           let bundled = try? JSONDecoder().decode(ResumeData.self, from: data) {
            return bundled
        }
        #else
        if let bundleURL = Bundle.main.url(forResource: "default_base_resume", withExtension: "json"),
           let data = try? Data(contentsOf: bundleURL),
           let bundled = try? JSONDecoder().decode(ResumeData.self, from: data) {
            return bundled
        }
        #endif

        // 3. In-memory baseline fallback
        return ResumeData(
            name: "Vishnu Thankappan",
            title: "Frontend Engineer",
            tagline: "Building fast, reliable, and accessible web platforms at enterprise scale",
            location: "India",
            email: "vishnuthankappan@techiewithbeard.com",
            linkedin: "www.linkedin.com/in/vishnu-thankappan",
            portfolio: "https://www.techiewithbeard.com/",
            summary: "Frontend Engineer with 8+ years of experience building fast, reliable, and accessible web platforms at enterprise scale. Proven track record of owning architecture end-to-end — from Nx monorepo design and shared component libraries to full testing pyramids.",
            experience: [
                ExperienceItem(
                    role: "Senior Frontend Engineer",
                    company: "Parnasoft Technologies — Client: AVEVA",
                    period: "March 2025 - Present",
                    location: "India",
                    highlights: [
                        "Lead Angular migration of entire large enterprise application from v15 to v20, adopting modern Angular practices including standalone components and signals.",
                        "Took full ownership of a large Nx monorepo supporting 5+ Angular applications in Linux/Docker environments, cutting build and test times by 25–35%.",
                        "Designed and migrated shared widget and UI libraries, reducing duplicated frontend code by 30–40%."
                    ]
                )
            ],
            education: [
                EducationItem(degree: "Master of Computer Applications", institution: "Manipal Academy of Higher Education", period: "2016-2018")
            ],
            skills: [
                "Frontend Architecture": ["Angular", "React", "TypeScript", "JavaScript", "Nx Monorepos", "Design Systems"],
                "Testing & Platform": ["Cypress", "Playwright", "Karma", "Git", "CI/CD", "Docker"]
            ]
        )
    }

    public func saveProfile(_ profile: ResumeData) {
        self.currentProfile = profile
        if let data = try? JSONEncoder().encode(profile) {
            try? data.write(to: storageURL, options: .atomic)
        }
    }

    public func resetToDefault() {
        try? FileManager.default.removeItem(at: storageURL)
        #if SWIFT_PACKAGE
        if let bundleURL = Bundle.module.url(forResource: "default_base_resume", withExtension: "json"),
           let data = try? Data(contentsOf: bundleURL),
           let bundled = try? JSONDecoder().decode(ResumeData.self, from: data) {
            self.currentProfile = bundled
            return
        }
        #else
        if let bundleURL = Bundle.main.url(forResource: "default_base_resume", withExtension: "json"),
           let data = try? Data(contentsOf: bundleURL),
           let bundled = try? JSONDecoder().decode(ResumeData.self, from: data) {
            self.currentProfile = bundled
            return
        }
        #endif
        self.currentProfile = Self.loadInitialProfile()
    }
}
