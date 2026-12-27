import SwiftUI

public struct MainTabView: View {
    @StateObject private var profileStore = ProfileStore.shared
    @StateObject private var historyStore = HistoryStore.shared
    @StateObject private var modelManager = ModelDownloadManager.shared

    @State private var currentResume: ResumeData
    @State private var currentAudit: CompetencyAuditReport? = nil
    @State private var currentScoreReport: ResumeScoreReport
    @State private var currentHiringNote: String
    @State private var currentStrictOnePage: Bool = false
    @State private var selectedTab: Int = 0

    public init() {
        let base = ProfileStore.shared.currentProfile
        _currentResume = State(initialValue: base)
        _currentScoreReport = State(initialValue: ResumeScoreChecker.audit(resume: base, targetRole: base.title, keywords: []))
        _currentHiringNote = State(initialValue: HiringNoteGenerator.generate(resume: base, targetRole: base.title, company: "Target Employer"))
    }

    public var body: some View {
        TabView(selection: $selectedTab) {
            JobInputView(
                onGenerated: { resume, audit, score, note, strictOnePage in
                    self.currentResume = resume
                    self.currentAudit = audit
                    self.currentScoreReport = score
                    self.currentHiringNote = note
                    self.currentStrictOnePage = strictOnePage
                    self.selectedTab = 1
                }
            )
            .tabItem {
                Label("Tailor", systemImage: "sparkles")
            }
            .tag(0)

            ResumePreviewView(
                resume: currentResume,
                scoreReport: currentScoreReport,
                hiringNote: currentHiringNote,
                strictOnePage: currentStrictOnePage
            )
            .tabItem {
                Label("Preview & PDF", systemImage: "doc.text.viewfinder")
            }
            .tag(1)

            ScoreBreakdownView(report: currentScoreReport)
                .tabItem {
                    Label("ATS Score", systemImage: "chart.bar.doc.horizontal")
                }
                .tag(2)

            OnDeviceModelsView()
                .tabItem {
                    Label("Local AI", systemImage: "cpu")
                }
                .tag(3)

            HistoryListView(
                onSelectHistory: { item in
                    self.currentResume = item.resumeData
                    self.currentHiringNote = item.hiringNote ?? ""
                    self.currentStrictOnePage = (item.documentType != "cv")
                    self.currentScoreReport = ResumeScoreChecker.audit(
                        resume: item.resumeData,
                        targetRole: item.role,
                        keywords: []
                    )
                    self.selectedTab = 1
                }
            )
            .tabItem {
                Label("History", systemImage: "clock.arrow.circlepath")
            }
            .tag(4)

            ProfileEditorView()
                .tabItem {
                    Label("My Profile", systemImage: "person.crop.circle")
                }
                .tag(5)
        }
    }
}
