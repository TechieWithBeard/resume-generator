import SwiftUI
#if canImport(WebKit)
import WebKit
#endif
#if canImport(UIKit)
import UIKit
#endif

public struct ResumePreviewView: View {
    public var resume: ResumeData
    public var scoreReport: ResumeScoreReport?
    public var hiringNote: String?

    @State private var selectedTemplate: String
    @State private var strictOnePage: Bool
    @State private var showingHiringNote: Bool = false
    @State private var showingScoreModal: Bool = false
    @State private var exportedPDFURL: URL? = nil
    @State private var isExporting: Bool = false
    @State private var exportError: String? = nil
    @State private var showingShareSheet: Bool = false

    public init(
        resume: ResumeData,
        scoreReport: ResumeScoreReport? = nil,
        hiringNote: String? = nil,
        strictOnePage: Bool = false
    ) {
        self.resume = resume
        self.scoreReport = scoreReport
        self.hiringNote = hiringNote
        _selectedTemplate = State(initialValue: resume.documentType == "cv" ? "cv_executive" : "modern")
        _strictOnePage = State(initialValue: strictOnePage && resume.documentType != "cv")
    }

    public var renderedHtml: String {
        let cfg = TemplateConfig(
            templateId: selectedTemplate,
            strictOnePage: strictOnePage && selectedTemplate != "cv_executive"
        )
        return HTMLTemplateEngine.render(
            resume: resume,
            templateId: selectedTemplate,
            config: cfg
        )
    }

    public var body: some View {
        NavigationStack {
            VStack(spacing: 0) {
                HStack(spacing: 8) {
                    Picker("Template", selection: $selectedTemplate) {
                        Text("Modern Tech").tag("modern")
                        Text("Executive").tag("executive")
                        Text("Compact 1P").tag("compact")
                        Text("CV Executive").tag("cv_executive")
                    }
                    .pickerStyle(.menu)

                    if selectedTemplate != "cv_executive" {
                        Button(action: { strictOnePage.toggle() }) {
                            HStack(spacing: 3) {
                                Image(systemName: strictOnePage ? "1.circle.fill" : "doc.on.doc")
                                Text(strictOnePage ? "1-Page" : "Auto")
                            }
                            .font(.caption2)
                            .fontWeight(.semibold)
                            .padding(.horizontal, 8)
                            .padding(.vertical, 5)
                            .background(strictOnePage ? Color.blue.opacity(0.16) : Color.gray.opacity(0.15))
                            .foregroundColor(strictOnePage ? .blue : .secondary)
                            .cornerRadius(8)
                        }
                    }

                    Spacer()

                    if let report = scoreReport {
                        Button(action: { showingScoreModal = true }) {
                            HStack(spacing: 4) {
                                Image(systemName: "checkmark.seal.fill")
                                    .foregroundColor(.green)
                                Text("ATS: \(report.overallScore) (\(report.grade))")
                                    .font(.caption)
                                    .fontWeight(.bold)
                            }
                            .padding(.horizontal, 10)
                            .padding(.vertical, 5)
                            .background(Color.green.opacity(0.15))
                            .cornerRadius(12)
                        }
                    }
                }
                .padding(.horizontal)
                .padding(.vertical, 8)
                .background(Color.appSecondaryBackground)

                #if canImport(WebKit)
                WebViewRepresentable(html: renderedHtml)
                    .edgesIgnoringSafeArea(.bottom)
                #else
                ScrollView {
                    Text(resume.summary)
                        .padding()
                }
                #endif
            }
            .navigationTitle(resume.targetCompany ?? "Resume Preview")
            .navigationBarTitleDisplayMode(.inline)
            .onChange(of: resume.documentType) { _, newType in
                selectedTemplate = newType == "cv" ? "cv_executive" : "modern"
            }
            .toolbar {
                ToolbarItem(placement: .topBarLeading) {
                    if let note = hiringNote, !note.isEmpty {
                        Button(action: { showingHiringNote = true }) {
                            Label("Cover Letter", systemImage: "envelope.fill")
                        }
                    }
                }

                ToolbarItem(placement: .topBarTrailing) {
                    Button(action: exportPDF) {
                        if isExporting {
                            ProgressView()
                        } else {
                            HStack(spacing: 4) {
                                Image(systemName: "arrow.down.doc.fill")
                                Text("PDF")
                            }
                            .fontWeight(.bold)
                        }
                    }
                    .disabled(isExporting)
                }
            }
            .sheet(isPresented: $showingHiringNote) {
                if let note = hiringNote {
                    HiringNoteModalView(
                        resume: resume,
                        noteText: note,
                        targetRole: resume.targetRole ?? resume.title,
                        company: resume.targetCompany
                    )
                }
            }
            .sheet(isPresented: $showingScoreModal) {
                if let report = scoreReport {
                    NavigationStack {
                        ScoreBreakdownView(report: report)
                            .toolbar {
                                ToolbarItem(placement: .topBarTrailing) {
                                    Button("Done") { showingScoreModal = false }
                                }
                            }
                    }
                }
            }
            .sheet(isPresented: $showingShareSheet) {
                if let url = exportedPDFURL {
                    ShareSheet(activityItems: [url])
                }
            }
            .alert("PDF Export Error", isPresented: Binding(
                get: { exportError != nil },
                set: { if !$0 { exportError = nil } }
            )) {
                Button("OK", role: .cancel) { exportError = nil }
            } message: {
                Text(exportError ?? "")
            }
        }
    }

    private func exportPDF() {
        #if canImport(UIKit)
        self.isExporting = true
        let fileName = PDFExporter.formattedFileName(
            name: resume.name,
            company: resume.targetCompany
        )
        let htmlSnapshot = self.renderedHtml

        Task { @MainActor in
            do {
                let url = try await PDFExporter.exportHTMLToPDF(html: htmlSnapshot, fileName: fileName)
                self.exportedPDFURL = url
                self.isExporting = false
                self.showingShareSheet = true
            } catch {
                self.exportError = error.localizedDescription
                self.isExporting = false
            }
        }
        #endif
    }
}

#if canImport(WebKit)
public struct WebViewRepresentable: UIViewRepresentable {
    public var html: String

    public init(html: String) {
        self.html = html
    }

    public func makeCoordinator() -> Coordinator {
        Coordinator()
    }

    public func makeUIView(context: Context) -> WKWebView {
        let config = WKWebViewConfiguration()
        let webView = WKWebView(frame: .zero, configuration: config)
        webView.isOpaque = false
        webView.backgroundColor = .white
        return webView
    }

    public func updateUIView(_ uiView: WKWebView, context: Context) {
        guard context.coordinator.lastLoadedHTML != html else { return }
        context.coordinator.lastLoadedHTML = html
        uiView.loadHTMLString(html, baseURL: nil)
    }

    public final class Coordinator {
        var lastLoadedHTML: String = ""
    }
}
#endif

#if canImport(UIKit)
public struct ShareSheet: UIViewControllerRepresentable {
    public var activityItems: [Any]

    public func makeUIViewController(context: Context) -> UIActivityViewController {
        UIActivityViewController(activityItems: activityItems, applicationActivities: nil)
    }

    public func updateUIViewController(_ uiViewController: UIActivityViewController, context: Context) {}
}
#endif
