import SwiftUI

public struct JobInputView: View {
    @ObservedObject private var profileStore = ProfileStore.shared
    @ObservedObject private var historyStore = HistoryStore.shared
    @ObservedObject private var modelManager = ModelDownloadManager.shared

    @State private var jobDescription: String = ""
    @State private var targetRoleOverride: String = ""
    @State private var documentType: String = "resume"
    @State private var selectedEngine: String = "heuristic" // "heuristic" or "local_slm"
    @State private var isGenerating: Bool = false
    @State private var preflightReport: CompetencyAuditReport? = nil
    @State private var detectedCompany: String? = nil
    @State private var detectedRole: String? = nil

    public var onGenerated: (ResumeData, CompetencyAuditReport, ResumeScoreReport, String) -> Void

    public init(onGenerated: @escaping (ResumeData, CompetencyAuditReport, ResumeScoreReport, String) -> Void) {
        self.onGenerated = onGenerated
    }

    public var body: some View {
        NavigationStack {
            Form {
                Section(header: Text("Document Paradigm")) {
                    Picker("Format", selection: $documentType) {
                        Text("1-2 Page Resume").tag("resume")
                        Text("Curriculum Vitae (CV)").tag("cv")
                    }
                    .pickerStyle(.segmented)
                }

                Section(header: Text("Execution Engine (100% On-Device)")) {
                    Picker("Engine", selection: $selectedEngine) {
                        Text("Deterministic ATS (Instant, 0MB)").tag("heuristic")
                        Text("Local SLM (GGUF Metal)").tag("local_slm")
                    }
                    .pickerStyle(.menu)

                    if selectedEngine == "local_slm" {
                        let downloaded = modelManager.downloadedModels
                        if downloaded.isEmpty {
                            HStack {
                                Image(systemName: "exclamationmark.triangle.fill")
                                    .foregroundColor(.orange)
                                Text("No local models downloaded yet. Using high-speed deterministic fallback.")
                                    .font(.caption)
                                    .foregroundColor(.secondary)
                            }
                        } else {
                            HStack {
                                Image(systemName: "checkmark.circle.fill")
                                    .foregroundColor(.green)
                                Text("Active: \(downloaded.first ?? "") (Quantized on Metal GPU)")
                                    .font(.caption)
                                    .foregroundColor(.secondary)
                            }
                        }
                    }
                }

                Section(header: Text("Target Job Description")) {
                    ZStack(alignment: .topLeading) {
                        if jobDescription.isEmpty {
                            Text("Paste job description, LinkedIn posting, or requirements here...")
                                .foregroundColor(.secondary)
                                .padding(.top, 8)
                                .padding(.leading, 5)
                        }
                        TextEditor(text: $jobDescription)
                            .frame(minHeight: 140)
                    }

                    HStack {
                        Button(action: pasteFromClipboard) {
                            Label("Paste Clipboard", systemImage: "doc.on.clipboard")
                        }
                        Spacer()
                        if !jobDescription.isEmpty {
                            Button("Clear", role: .destructive) {
                                jobDescription = ""
                                preflightReport = nil
                            }
                        }
                    }
                }

                Section(header: Text("Optional Customization Override")) {
                    TextField("Target Job Title (Auto-detected if empty)", text: $targetRoleOverride)
                }

                if let audit = preflightReport {
                    Section(header: Text("Preflight Match Analysis")) {
                        HStack {
                            Text("Match Score:")
                            Spacer()
                            Text("\(audit.matchScore)%")
                                .fontWeight(.bold)
                                .foregroundColor(audit.matchScore >= 80 ? .green : .orange)
                        }

                        if let comp = detectedCompany {
                            HStack {
                                Text("Detected Employer:")
                                Spacer()
                                Text(comp).fontWeight(.semibold)
                            }
                        }

                        if let role = detectedRole {
                            HStack {
                                Text("Target Role:")
                                Spacer()
                                Text(role).fontWeight(.semibold)
                            }
                        }

                        if !audit.directMatches.isEmpty {
                            Text("Matched Skills: \(audit.directMatches.prefix(6).joined(separator: ", "))")
                                .font(.caption)
                                .foregroundColor(.secondary)
                        }
                    }
                }

                Section {
                    Button(action: runPreflight) {
                        HStack {
                            Spacer()
                            Image(systemName: "magnifyingglass")
                            Text("Analyze & Preflight Match")
                            Spacer()
                        }
                    }
                    .disabled(jobDescription.trimmingCharacters(in: .whitespacesAndNewlines).isEmpty)

                    Button(action: generateResume) {
                        HStack {
                            Spacer()
                            if isGenerating {
                                ProgressView()
                                    .progressViewStyle(CircularProgressViewStyle(tint: .white))
                                    .padding(.trailing, 8)
                                Text("Tailoring Resume On-Device...")
                            } else {
                                Image(systemName: "sparkles")
                                Text("Generate Tailored \(documentType == "cv" ? "CV" : "Resume")")
                            }
                            Spacer()
                        }
                        .fontWeight(.bold)
                        .padding(.vertical, 4)
                    }
                    .buttonStyle(.borderedProminent)
                    .tint(.blue)
                    .disabled(jobDescription.trimmingCharacters(in: .whitespacesAndNewlines).isEmpty || isGenerating)
                }
            }
            .navigationTitle("Resume Architect")
        }
    }

    private func pasteFromClipboard() {
        #if canImport(UIKit)
        if let clip = UIPasteboard.general.string {
            self.jobDescription = clip
            runPreflight()
        }
        #endif
    }

    private func runPreflight() {
        let meta = JobKeywordExtractor.extract(
            jobText: jobDescription,
            targetTitle: targetRoleOverride.isEmpty ? nil : targetRoleOverride
        )
        self.detectedCompany = meta.targetCompany
        self.detectedRole = meta.targetRole

        let audit = CompetencyAuditor.audit(
            base: profileStore.currentProfile,
            keywords: meta.keywords,
            targetRole: meta.targetRole
        )
        self.preflightReport = audit
    }

    private func generateResume() {
        self.isGenerating = true

        DispatchQueue.global(qos: .userInitiated).async {
            let meta = JobKeywordExtractor.extract(
                jobText: self.jobDescription,
                targetTitle: self.targetRoleOverride.isEmpty ? nil : self.targetRoleOverride
            )

            let audit = CompetencyAuditor.audit(
                base: self.profileStore.currentProfile,
                keywords: meta.keywords,
                targetRole: meta.targetRole
            )

            let aligned = HeuristicResumeAligner.align(
                base: self.profileStore.currentProfile,
                audit: audit,
                targetRole: meta.targetRole,
                company: meta.targetCompany,
                documentType: self.documentType
            )

            let templateId = self.documentType == "cv" ? "cv_executive" : "modern"
            let renderedHtml = HTMLTemplateEngine.render(
                resume: aligned,
                templateId: templateId
            )

            let score = ResumeScoreChecker.audit(
                resume: aligned,
                targetRole: meta.targetRole,
                keywords: meta.keywords
            )

            let note = HiringNoteGenerator.generate(
                resume: aligned,
                targetRole: meta.targetRole,
                company: meta.targetCompany
            )

            DispatchQueue.main.async {
                self.historyStore.addEntry(
                    company: meta.targetCompany ?? "Direct Application",
                    role: meta.targetRole,
                    documentType: self.documentType,
                    resumeData: aligned,
                    renderedHtml: renderedHtml,
                    score: score.overallScore,
                    hiringNote: note
                )

                self.isGenerating = false
                self.onGenerated(aligned, audit, score, note)
            }
        }
    }
}
