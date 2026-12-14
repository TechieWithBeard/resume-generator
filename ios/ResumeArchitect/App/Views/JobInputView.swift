import SwiftUI
#if canImport(UIKit)
import UIKit
#endif

public struct JobInputView: View {
    @ObservedObject private var profileStore = ProfileStore.shared
    @ObservedObject private var historyStore = HistoryStore.shared
    @ObservedObject private var modelManager = ModelDownloadManager.shared

    @State private var jobDescription: String = ""
    @State private var targetRoleOverride: String = ""
    @State private var documentType: String = "resume"
    @State private var strictOnePage: Bool = true
    @State private var isGenerating: Bool = false
    @State private var generationStatusText: String = ""
    @State private var generationMilestones: [StrategicAlignmentMilestone] = []
    @State private var preflightReport: CompetencyAuditReport? = nil
    @State private var detectedCompany: String? = nil
    @State private var detectedRole: String? = nil
    @State private var generationError: String? = nil

    private let sampleJobs: [(label: String, company: String, role: String, text: String)] = [
        (
            label: "Promptwatch (Full Stack)",
            company: "Promptwatch",
            role: "Senior Full-Stack Developer",
            text: """
            About the job
            Build features end to end, from the data model to the production UI, on a platform that collects 100M+ data points a day from ChatGPT, Claude, Perplexity, Gemini, Google AI Overviews and the other major AI engines.
            As our Senior Full-Stack Developer, you'll own features from start to finish: scope them with product and design, build the schema and the API, ship the UI, and keep an eye on them in production.
            About us & our engineering stack
            Promptwatch is building the leading platform for Generative Engine Optimization (GEO), helping brands understand, measure, and improve how they appear across AI search platforms.
            The stack is a TypeScript monorepo (React, Next.js, Fastify, Prisma, tRPC) on Postgres, Elasticsearch, Redis, and ClickHouse, running on Google Cloud.
            Requirements:
            - 5+ years of experience building production web applications
            - Strong experience with TypeScript, React, and Node.js
            - Vitest, Playwright, and strong automated testing habits
            HQ at Leidseplein, in the heart of Amsterdam.
            """
        ),
        (
            label: "JioHotstar (Staff SDE)",
            company: "JioHotstar",
            role: "Staff Software Development Engineer",
            text: """
            Job Summary: As a Staff Software Development Engineer, you will demonstrate strong independence and technical proficiency while collaborating effectively within the team.
            About the team: At JioHotstar, the Viewer Experience (VX) org is at the heart of how millions discover, engage with, and fall in love with our platform.
            Skills & Attributes:
            - Strong experience in JavaScript language, especially React
            - Deep knowledge about how browsers work
            - Deep understanding about design & architecture patterns
            - Proficient understanding of Git
            """
        ),
        (
            label: "Thermo Fisher (Lead UI)",
            company: "Thermo Fisher Scientific",
            role: "Lead UI Engineer",
            text: """
            Company logo for, Thermo Fisher Scientific.
            Thermo Fisher Scientific

            Lead UI Engineer
            Bengaluru East, Karnataka, India

            About the job
            As part of the Thermo Fisher Scientific team, you will design and implement sophisticated solutions across our product portfolio.
            Key Responsibilities:
            - Design and develop scalable, maintainable, and high-performance frontend applications using Angular and React.
            - Build rich, interactive, and data-driven visualizations using eCharts/Highcharts and responsive UI with CSS Grid, Flexbox, SCSS, HTML5.
            - Integrate frontend applications with backend systems through REST APIs, WebSockets.
            - Mentor and provide technical guidance to frontend developers. Conduct code reviews.
            """
        ),
        (
            label: "Capgemini (Angular)",
            company: "Capgemini Engineering",
            role: "Senior Frontend Angular",
            text: """
            Senior Frontend Angular
            Bangalore

            Apply for this job
            At Capgemini Engineering, the world leader in engineering services, we bring together a global team of engineers, scientists, and architects.

            Your Role:
            - Design and develop modern, scalable, and maintainable web applications using Angular 21+.
            - Integrate frontend applications with backend systems through REST APIs.
            - Collaborate with developers, QA teams, and support deployment activities in Linux/Docker environments.

            Your Profile:
            - 10+ years of frontend development experience with strong expertise in Angular 21+, TypeScript, JavaScript, HTML5, CSS3, OOP, Linux, Docker, Docker Compose.
            """
        ),
        (
            label: "DUO (Dutch Angular)",
            company: "Dienst Uitvoering Onderwijs (DUO)",
            role: "Frontend Developer Angular",
            text: """
            Dit ga je doen
            Als Frontend Developer Angular bij de Dienst Uitvoering Onderwijs (DUO) werk je aan applicaties en websites waar bezoekers en collega’s dagelijks op vertrouwen.
            Je werkt aan openbare websites en applicaties rondom duo.nl.
            Dit vragen wij:
            - Ervaring met Angular, bij voorkeur met recente versies
            - Kennis van componenten, structuur, state management en herbruikbaarheid
            - Ervaring met oude en nieuwe code naast elkaar
            Over Dienst Uitvoering Onderwijs (DUO)
            """
        )
    ]

    public var onGenerated: (ResumeData, CompetencyAuditReport, ResumeScoreReport, String, Bool) -> Void

    public init(onGenerated: @escaping (ResumeData, CompetencyAuditReport, ResumeScoreReport, String, Bool) -> Void) {
        self.onGenerated = onGenerated
    }

    public var body: some View {
        NavigationStack {
            Form {
                Section(header: Text("Quick-Load Sample Postings")) {
                    ScrollView(.horizontal, showsIndicators: false) {
                        HStack(spacing: 8) {
                            ForEach(sampleJobs, id: \.label) { sample in
                                Button(action: { loadSample(sample) }) {
                                    HStack(spacing: 4) {
                                        Image(systemName: "doc.text.badge.plus")
                                        Text(sample.label)
                                    }
                                    .font(.caption)
                                    .fontWeight(.semibold)
                                    .padding(.horizontal, 10)
                                    .padding(.vertical, 6)
                                    .background(Color.blue.opacity(0.12))
                                    .cornerRadius(8)
                                }
                                .buttonStyle(.plain)
                            }
                        }
                        .padding(.vertical, 4)
                    }
                }

                Section(header: Text("Document Settings")) {
                    Picker("Format", selection: $documentType) {
                        Text("Targeted Resume").tag("resume")
                        Text("Curriculum Vitae (CV)").tag("cv")
                    }
                    .pickerStyle(.segmented)

                    if documentType == "resume" {
                        Toggle(isOn: $strictOnePage) {
                            VStack(alignment: .leading, spacing: 2) {
                                Text("Strict 1-Page Limit")
                                    .font(.subheadline)
                                    .fontWeight(.semibold)
                                Text("Condenses bullets cleanly to fit on a single page without clipping metrics.")
                                    .font(.caption2)
                                    .foregroundColor(.secondary)
                            }
                        }
                        .accessibilityIdentifier("strictOnePageToggle")
                    }
                }

                Section(header: Text("Active Tailoring Engine")) {
                    let activeSelection = modelManager.activeModelSelection()
                    HStack {
                        Image(systemName: activeSelection != nil ? "cpu.fill" : "bolt.badge.shield.half.filled")
                            .foregroundColor(activeSelection != nil ? .purple : .blue)
                        VStack(alignment: .leading, spacing: 2) {
                            #if targetEnvironment(simulator)
                            Text("Simulator Engine (Verified Heuristics)")
                                .font(.subheadline)
                                .fontWeight(.semibold)
                            Text("Zero-hallucination alignment active. Download & run GGUF Metal models on physical iPhone.")
                                .font(.caption2)
                                .foregroundColor(.secondary)
                            #else
                            Text(activeSelection != nil ? "On-Device LLM: \(activeSelection!.info.name)" : "Verified Heuristic Engine (Offline)")
                                .font(.subheadline)
                                .fontWeight(.semibold)
                            Text(activeSelection != nil
                                 ? "Memory headroom: ~\(modelManager.getAvailableDeviceMemoryMB()) MB • Auto-guards against OOM."
                                 : "Truth-grounded alignment active. Download Qwen 2.5 or Llama 3.2 in Local AI tab for neural rewrites.")
                                .font(.caption2)
                                .foregroundColor(.secondary)
                            #endif
                        }
                    }
                    .padding(.vertical, 2)
                }

                if !generationMilestones.isEmpty {
                    Section(header: Text("AI Strategic Alignment Pipeline")) {
                        VStack(alignment: .leading, spacing: 10) {
                            ForEach(generationMilestones) { milestone in
                                HStack(alignment: .top, spacing: 8) {
                                    Image(systemName: milestone.icon)
                                        .foregroundColor(.blue)
                                        .font(.caption)
                                        .padding(.top, 2)
                                    VStack(alignment: .leading, spacing: 2) {
                                        Text(milestone.title)
                                            .font(.caption)
                                            .fontWeight(.bold)
                                        Text(milestone.detail)
                                            .font(.caption2)
                                            .foregroundColor(.secondary)
                                    }
                                }
                            }
                        }
                        .padding(.vertical, 4)
                    }
                }

                Section(header: Text("Target Job Description")) {
                    ZStack(alignment: .topLeading) {
                        if jobDescription.isEmpty {
                            Text("Paste job description, or tap a sample button above...")
                                .foregroundColor(.secondary)
                                .padding(.top, 8)
                                .padding(.leading, 5)
                        }
                        TextEditor(text: $jobDescription)
                            .frame(minHeight: 120)
                            .accessibilityIdentifier("jobDescriptionEditor")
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
                                detectedCompany = nil
                                detectedRole = nil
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
                    .accessibilityIdentifier("preflightButton")
                    .disabled(jobDescription.trimmingCharacters(in: .whitespacesAndNewlines).isEmpty)

                    Button(action: generateResume) {
                        HStack {
                            Spacer()
                            if isGenerating {
                                ProgressView()
                                    .progressViewStyle(CircularProgressViewStyle(tint: .white))
                                    .padding(.trailing, 8)
                                Text(generationStatusText.isEmpty ? "Generating On-Device..." : generationStatusText)
                            } else {
                                Image(systemName: "sparkles")
                                Text("Generate Tailored \(documentType == "cv" ? "CV" : "Resume")")
                            }
                            Spacer()
                        }
                        .fontWeight(.bold)
                        .padding(.vertical, 4)
                    }
                    .accessibilityIdentifier("generateButton")
                    .buttonStyle(.borderedProminent)
                    .tint(.blue)
                    .disabled(jobDescription.trimmingCharacters(in: .whitespacesAndNewlines).isEmpty || isGenerating)
                }
            }
            .navigationTitle("Resume Architect")
            .alert("Generation Notice", isPresented: Binding(
                get: { generationError != nil },
                set: { if !$0 { generationError = nil } }
            )) {
                Button("OK", role: .cancel) { generationError = nil }
            } message: {
                Text(generationError ?? "")
            }
        }
    }

    private func loadSample(_ sample: (label: String, company: String, role: String, text: String)) {
        self.jobDescription = sample.text
        self.targetRoleOverride = sample.role
        runPreflight()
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
        let jd = jobDescription
        let overrideTitle = targetRoleOverride.isEmpty ? nil : targetRoleOverride
        let meta = JobKeywordExtractor.extract(jobText: jd, targetTitle: overrideTitle)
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
        let jdSnapshot = self.jobDescription.trimmingCharacters(in: .whitespacesAndNewlines)
        guard !jdSnapshot.isEmpty else { return }

        let roleOverrideSnapshot = self.targetRoleOverride.trimmingCharacters(in: .whitespacesAndNewlines)
        let docTypeSnapshot = self.documentType
        let onePageSnapshot = (docTypeSnapshot != "cv") && self.strictOnePage
        let baseSnapshot = self.profileStore.currentProfile

        self.isGenerating = true
        self.generationStatusText = "Analyzing Job Specification..."
        self.generationMilestones = []

        Task.detached(priority: .userInitiated) {
            let meta = JobKeywordExtractor.extract(
                jobText: jdSnapshot,
                targetTitle: roleOverrideSnapshot.isEmpty ? nil : roleOverrideSnapshot
            )

            let (aligned, audit, note, _) = await LocalSLMInference.runAlignmentPipeline(
                base: baseSnapshot,
                targetRole: meta.targetRole,
                company: meta.targetCompany,
                keywords: meta.keywords,
                documentType: docTypeSnapshot,
                strictOnePage: onePageSnapshot
            ) { milestone in
                await MainActor.run {
                    self.generationStatusText = milestone.title
                    self.generationMilestones.append(milestone)
                }
            }

            let templateId = docTypeSnapshot == "cv" ? "cv_executive" : "modern"
            let config = TemplateConfig(templateId: templateId, strictOnePage: onePageSnapshot)
            let renderedHtml = HTMLTemplateEngine.render(
                resume: aligned,
                templateId: templateId,
                config: config
            )

            let score = ResumeScoreChecker.audit(
                resume: aligned,
                targetRole: meta.targetRole,
                keywords: meta.keywords
            )

            await MainActor.run {
                self.detectedCompany = meta.targetCompany
                self.detectedRole = meta.targetRole
                self.preflightReport = audit

                self.historyStore.addEntry(
                    company: meta.targetCompany ?? "Direct Application",
                    role: meta.targetRole,
                    documentType: docTypeSnapshot,
                    resumeData: aligned,
                    renderedHtml: renderedHtml,
                    score: score.overallScore,
                    hiringNote: note
                )

                self.isGenerating = false
                self.generationStatusText = ""
                self.onGenerated(aligned, audit, score, note, onePageSnapshot)
            }
        }
    }
}
