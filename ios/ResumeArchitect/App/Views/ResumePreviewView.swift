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

    @State private var selectedTemplate: String = "modern"
    @State private var showingHiringNote: Bool = false
    @State private var showingScoreModal: Bool = false
    @State private var exportedPDFURL: URL? = nil
    @State private var isExporting: Bool = false
    @State private var showingShareSheet: Bool = false

    public init(resume: ResumeData, scoreReport: ResumeScoreReport? = nil, hiringNote: String? = nil) {
        self.resume = resume
        self.scoreReport = scoreReport
        self.hiringNote = hiringNote
    }

    public var renderedHtml: String {
        HTMLTemplateEngine.render(
            resume: resume,
            templateId: selectedTemplate
        )
    }

    public var body: some View {
        NavigationStack {
            VStack(spacing: 0) {
                // Top controls bar
                HStack {
                    Picker("Template", selection: $selectedTemplate) {
                        Text("Modern Tech").tag("modern")
                        Text("Executive").tag("executive")
                        Text("Compact").tag("compact")
                        Text("CV Executive").tag("cv_executive")
                    }
                    .pickerStyle(.menu)

                    Spacer()

                    if let report = scoreReport {
                        Button(action: { showingScoreModal = true }) {
                            HStack(spacing: 4) {
                                Image(systemName: "checkmark.seal.fill")
                                    .foregroundColor(.green)
                                Text("ATS: \(report.overallScore)/100 (\(report.grade))")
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

                // Document Live Preview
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
            .toolbar {
                ToolbarItem(placement: .topBarLeading) {
                    if hiringNote != nil {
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
        }
    }

    private func exportPDF() {
        #if canImport(UIKit)
        self.isExporting = true
        let fileName = PDFExporter.formattedFileName(
            name: resume.name,
            company: resume.targetCompany
        )

        Task {
            do {
                let url = try await PDFExporter.exportHTMLToPDF(html: renderedHtml, fileName: fileName)
                await MainActor.run {
                    self.exportedPDFURL = url
                    self.isExporting = false
                    self.showingShareSheet = true
                }
            } catch {
                await MainActor.run {
                    self.isExporting = false
                }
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

    public func makeUIView(context: Context) -> WKWebView {
        let config = WKWebViewConfiguration()
        let webView = WKWebView(frame: .zero, configuration: config)
        webView.isOpaque = false
        webView.backgroundColor = .white
        return webView
    }

    public func updateUIView(_ uiView: WKWebView, context: Context) {
        uiView.loadHTMLString(html, baseURL: nil)
    }
}
#endif

#if canImport(UIKit)
public struct ShareSheet: UIViewControllerRepresentable {
    public var activityItems: [Any]

    public func makeUIViewController(context: Context) -> UIActivityViewController {
        let controller = UIActivityViewController(activityItems: activityItems, applicationActivities: nil)
        return controller
    }

    public func updateUIViewController(_ uiViewController: UIActivityViewController, context: Context) {}
}
#endif
