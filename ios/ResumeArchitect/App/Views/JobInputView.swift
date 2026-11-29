import SwiftUI

public struct JobInputView: View {
    @ObservedObject private var profileStore = ProfileStore.shared
    @ObservedObject private var historyStore = HistoryStore.shared
    @ObservedObject private var modelManager = ModelDownloadManager.shared

    @State private var jobDescription: String = ""
    @State private var targetRoleOverride: String = ""
    @State private var documentType: String = "resume"
    @State private var isGenerating: Bool = false
    @State private var generationStatusText: String = ""
    @State private var generationMilestones: [StrategicAlignmentMilestone] = []
    @State private var preflightReport: CompetencyAuditReport? = nil
    @State private var detectedCompany: String? = nil
    @State private var detectedRole: String? = nil

    private let sampleJobs: [(label: String, company: String, role: String, text: String)] = [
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
            Role Overview:
            We are looking for a highly experienced Lead UI Engineer with 12–15 years of software development experience and strong expertise in building scalable, high-performance, and responsive web applications.
            The ideal candidate should have deep hands-on experience with Angular, React, TypeScript, eCharts, frontend integration, and responsive UI development.
            Key Responsibilities:
            - Design and develop scalable, maintainable, and high-performance frontend applications using Angular and React.
            - Define and drive frontend architecture, coding standards, and engineering best practices.
            - Build rich, interactive, and data-driven visualizations using eCharts. Develop dashboards, charts, graphs for complex datasets.
            - Design and implement responsive user interfaces with CSS Grid, Flexbox, SCSS, HTML5.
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
            At Capgemini Engineering, the world leader in engineering services, we bring together a global team of engineers, scientists, and architects to help the world’s most innovative companies unleash their potential.

            Your Role:
            - Design and develop modern, scalable, and maintainable web applications using Angular 21+.
            - Build reusable frontend modules, components, and responsive user interfaces.
            - Integrate frontend applications with backend systems through REST APIs.
            - Contribute to frontend architecture, technical decisions, and engineering best practices.
            - Collaborate with developers, QA teams, and support deployment activities in Linux/Docker environments.

            Your Profile:
            - 10+ years of frontend development experience with strong expertise in Angular 21+.
            - Strong programming skills in TypeScript, JavaScript, HTML5, and CSS3.
            - Solid understanding of Object-Oriented Programming (OOP) principles and reusable component design.
            - Hands-on experience with Linux, Docker, Docker Compose, and strong English communication skills.
            """
        ),
        (
            label: "Apple (Web Architect)",
            company: "Apple Inc",
            role: "Principal Web Architect",
            text: """
            Join Apple Inc as a Principal Web Architect.
            Location: Cupertino, CA / Hybrid / Remote.

            Responsibilities:
            - Architect mission-critical web applications supporting global hardware supply chains and developer portals.
            - Lead technical direction for large-scale Nx monorepo ecosystems and microfrontend architectures.
            - Drive performance optimization, accessibility (WCAG), and modern design systems.
            - Provide architectural guidance and mentorship to senior engineers.
            """
        ),
        (
            label: "DUO (Frontend Angular)",
            company: "Dienst Uitvoering Onderwijs (DUO)",
            role: "Frontend Developer Angular",
            text: """
            Dit ga je doen

            Als Frontend Developer Angular bij de Dienst Uitvoering Onderwijs (DUO) werk je aan applicaties en websites waar bezoekers en collega’s dagelijks op vertrouwen. Je bouwt nieuwe functionaliteit, maar kijkt ook kritisch naar wat er al is en hoe dat beter kan. Juist die combinatie van bouwen, verbeteren en structureren maakt dit werk interessant als je je verder wilt ontwikkelen in je vak of vanuit je ervaring richting wilt geven aan de frontend.

            Jouw rol

            Je werkt aan openbare websites en applicaties die bezoekers ondersteunen bij verschillende processen rondom duo.nl, een belangrijke digitale ingang van DUO. Deze omgeving wordt dagelijks intensief gebruikt, waardoor een duidelijke, gebruiksvriendelijke en betrouwbare gebruikersinterface (UI) essentieel is.

            Als Frontend Developer Angular bouw je nieuwe Angular-applicaties en denk je tegelijkertijd mee over hoe de frontend slimmer en consistenter kan worden ingericht, van componentstructuur tot state management.

            Concreet betekent dat:
            - Je ontwikkelt nieuwe applicaties in Angular.
            - Je maakt bestaande code overzichtelijker en beter onderhoudbaar.
            - Je werkt samen met UX-specialisten, backenddevelopers en andere frontenddevelopers.

            Afhankelijk van je ervaring verschuift je rol. Als medior neem je steeds meer verantwoordelijkheid voor je werkzaamheden en de kwaliteit van de code, terwijl je als senior ook richting geeft aan technische keuzes op het gebied van structuur, aanpak en kwaliteit.

            Dit vragen wij:
            - Ervaring met Angular, bij voorkeur met recente versies.
            - Kennis van hoe je een frontend onderhoudbaar opbouwt, met aandacht voor componenten, structuur en herbruikbaarheid.
            - Ervaring met het werken in een codebase waarin oude en nieuwe code naast elkaar bestaan.
            - Het vermogen om mee te denken over hoe bestaande oplossingen technisch beter kunnen.
            """
        )
    ]

    public var onGenerated: (ResumeData, CompetencyAuditReport, ResumeScoreReport, String) -> Void

    public init(onGenerated: @escaping (ResumeData, CompetencyAuditReport, ResumeScoreReport, String) -> Void) {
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

                Section(header: Text("Document Paradigm")) {
                    Picker("Format", selection: $documentType) {
                        Text("1-2 Page Resume").tag("resume")
                        Text("Curriculum Vitae (CV)").tag("cv")
                    }
                    .pickerStyle(.segmented)
                }

                Section(header: Text("Tailoring Engine (100% Offline)")) {
                    HStack {
                        Image(systemName: "bolt.badge.shield.half.filled")
                            .foregroundColor(.blue)
                        VStack(alignment: .leading, spacing: 2) {
                            Text("Dynamic Zero-Hallucination Engine")
                                .font(.subheadline)
                                .fontWeight(.semibold)
                            Text("Full dynamic alignment: reframes highlights, reorganizes skills, generates tailored summary & cover letter.")
                                .font(.caption2)
                                .foregroundColor(.secondary)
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
                    .buttonStyle(.borderedProminent)
                    .tint(.blue)
                    .disabled(jobDescription.trimmingCharacters(in: .whitespacesAndNewlines).isEmpty || isGenerating)
                }
            }
            .navigationTitle("Resume Architect")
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
        self.generationStatusText = "Analyzing Job Specification..."
        self.generationMilestones = []

        Task {
            let meta = JobKeywordExtractor.extract(
                jobText: self.jobDescription,
                targetTitle: self.targetRoleOverride.isEmpty ? nil : self.targetRoleOverride
            )

            let (aligned, audit, note, _) = await LocalSLMInference.runAlignmentPipeline(
                base: self.profileStore.currentProfile,
                targetRole: meta.targetRole,
                company: meta.targetCompany,
                keywords: meta.keywords,
                documentType: self.documentType
            ) { milestone in
                await MainActor.run {
                    self.generationStatusText = milestone.title
                    self.generationMilestones.append(milestone)
                }
            }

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

            await MainActor.run {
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
                self.generationStatusText = ""
                self.onGenerated(aligned, audit, score, note)
            }
        }
    }
}
