import SwiftUI
#if canImport(WebKit)
import WebKit
#endif

public struct MainTabView: View {
    @StateObject private var profileStore = ProfileStore.shared
    @StateObject private var historyStore = HistoryStore.shared
    @StateObject private var modelManager = ModelDownloadManager.shared

    @State private var currentResume: ResumeData? = nil
    @State private var currentAudit: CompetencyAuditReport? = nil
    @State private var currentScoreReport: ResumeScoreReport? = nil
    @State private var currentHiringNote: String? = nil
    @State private var selectedTab: Int = 0

    public init() {}

    public var body: some View {
        TabView(selection: $selectedTab) {
            JobInputView(
                onGenerated: { resume, audit, score, note in
                    self.currentResume = resume
                    self.currentAudit = audit
                    self.currentScoreReport = score
                    self.currentHiringNote = note
                    self.selectedTab = 1 // Switch to Preview
                }
            )
            .tabItem {
                Label("Tailor", systemImage: "sparkles")
            }
            .tag(0)

            ResumePreviewView(
                resume: currentResume ?? profileStore.currentProfile,
                scoreReport: currentScoreReport,
                hiringNote: currentHiringNote
            )
            .tabItem {
                Label("Preview & PDF", systemImage: "doc.text.viewfinder")
            }
            .tag(1)

            if let report = currentScoreReport {
                ScoreBreakdownView(report: report)
                    .tabItem {
                        Label("ATS Score", systemImage: "chart.bar.doc.horizontal")
                    }
                    .tag(2)
            }

            OnDeviceModelsView()
                .tabItem {
                    Label("Local AI", systemImage: "cpu")
                }
                .tag(3)

            HistoryListView(
                onSelectHistory: { item in
                    self.currentResume = item.resumeData
                    self.currentHiringNote = item.hiringNote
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
