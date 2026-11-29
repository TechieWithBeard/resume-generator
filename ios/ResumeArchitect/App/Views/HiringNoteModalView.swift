import SwiftUI
#if canImport(UIKit)
import UIKit
#endif

public struct HiringNoteModalView: View {
    public var resume: ResumeData
    public var noteText: String
    public var targetRole: String
    public var company: String?

    @Environment(\.dismiss) private var dismiss
    @State private var copied: Bool = false
    @State private var exportedPDFURL: URL? = nil
    @State private var isExporting: Bool = false
    @State private var showingShareSheet: Bool = false

    public init(resume: ResumeData, noteText: String, targetRole: String, company: String? = nil) {
        self.resume = resume
        self.noteText = noteText
        self.targetRole = targetRole
        self.company = company
    }

    public var body: some View {
        NavigationStack {
            ScrollView {
                VStack(alignment: .leading, spacing: 16) {
                    HStack {
                        VStack(alignment: .leading) {
                            Text("Application Note")
                                .font(.headline)
                            Text("Personalized for \(company ?? "Hiring Organization")")
                                .font(.caption)
                                .foregroundColor(.secondary)
                        }
                        Spacer()
                        Button(action: copyToClipboard) {
                            HStack(spacing: 4) {
                                Image(systemName: copied ? "checkmark" : "doc.on.doc")
                                Text(copied ? "Copied" : "Copy Note")
                            }
                            .font(.caption)
                            .fontWeight(.semibold)
                            .padding(.horizontal, 10)
                            .padding(.vertical, 6)
                            .background(Color.blue.opacity(0.12))
                            .cornerRadius(8)
                        }
                    }
                    .padding(.bottom, 8)

                    Text(noteText)
                        .font(.system(.body, design: .serif))
                        .lineSpacing(4)
                        .padding()
                        .background(Color.appSecondaryBackground)
                        .cornerRadius(12)
                }
                .padding()
            }
            .navigationTitle("Message to Hiring Team")
            .navigationBarTitleDisplayMode(.inline)
            .toolbar {
                ToolbarItem(placement: .topBarLeading) {
                    Button("Close") { dismiss() }
                }

                ToolbarItem(placement: .topBarTrailing) {
                    Button(action: exportCoverLetterPDF) {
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
            .sheet(isPresented: $showingShareSheet) {
                if let url = exportedPDFURL {
                    ShareSheet(activityItems: [url])
                }
            }
        }
    }

    private func copyToClipboard() {
        #if canImport(UIKit)
        UIPasteboard.general.string = noteText
        copied = true
        DispatchQueue.main.asyncAfter(deadline: .now() + 2) {
            copied = false
        }
        #endif
    }

    private func exportCoverLetterPDF() {
        #if canImport(UIKit)
        self.isExporting = true
        let fileName = PDFExporter.formattedFileName(
            name: resume.name,
            company: company,
            isHiringNote: true
        )

        let html = HTMLTemplateEngine.renderHiringNote(
            resume: resume,
            noteText: noteText,
            targetRole: targetRole,
            company: company
        )

        Task {
            do {
                let url = try await PDFExporter.exportHTMLToPDF(html: html, fileName: fileName)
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
