import Foundation

public enum HeuristicResumeAligner {
    
    // MARK: - 1. Total Years of Experience Extraction
    public static func extractExperienceYears(base: ResumeData) -> String {
        let pattern = "\\b(\\d+\\+?\\s*(?:years?|yrs?))\\b"
        if let regex = try? NSRegularExpression(pattern: pattern, options: [.caseInsensitive]) {
            let range = NSRange(base.summary.startIndex..., in: base.summary)
            if let match = regex.firstMatch(in: base.summary, options: [], range: range),
               let matchRange = Range(match.range(at: 1), in: base.summary) {
                let rawMatch = String(base.summary[matchRange]).trimmingCharacters(in: .whitespacesAndNewlines)
                if !rawMatch.contains("+") {
                    if let numRegex = try? NSRegularExpression(pattern: "\\d+"),
                       let numMatch = numRegex.firstMatch(in: rawMatch, range: NSRange(rawMatch.startIndex..., in: rawMatch)),
                       let numRange = Range(numMatch.range, in: rawMatch) {
                        return "\(rawMatch[numRange])+ years"
                    }
                }
                return rawMatch
            }
        }

        var years: [Int] = []
        var hasPresent = false
        let yearRegex = try? NSRegularExpression(pattern: "\\b(19\\d\\d|20\\d\\d)\\b")

        for exp in base.experience {
            let pLow = exp.period.lowercased()
            if pLow.contains("present") || pLow.contains("current") || pLow.contains("now") {
                hasPresent = true
            }
            if let yearRegex = yearRegex {
                let matches = yearRegex.matches(in: exp.period, range: NSRange(exp.period.startIndex..., in: exp.period))
                for m in matches {
                    if let r = Range(m.range(at: 1), in: exp.period), let y = Int(exp.period[r]) {
                        years.append(y)
                    }
                }
            }
        }

        if !years.isEmpty {
            let minY = years.min()!
            let currentYear = Calendar.current.component(.year, from: Date())
            let maxY = hasPresent ? currentYear : years.max()!
            let diff = maxY - minY
            if diff >= 1 {
                return "\(diff)+ years"
            }
        }
        return "8+ years"
    }

    // MARK: - 2. Recent Companies Extraction
    public static func extractRecentCompanies(base: ResumeData) -> [String] {
        var companies: [String] = []
        for exp in base.experience.prefix(2) {
            let raw = exp.company.trimmingCharacters(in: .whitespacesAndNewlines)
            guard !raw.isEmpty else { continue }
            if raw.lowercased().contains("client:") {
                let parts = raw.components(separatedBy: CharacterSet(charactersIn: ":"))
                if let lastPart = parts.last?.trimmingCharacters(in: .whitespacesAndNewlines) {
                    let clean = lastPart.components(separatedBy: CharacterSet(charactersIn: "-—|")).first?.trimmingCharacters(in: .whitespacesAndNewlines) ?? ""
                    if !clean.isEmpty && !companies.contains(clean) {
                        companies.append(clean)
                    }
                }
            } else {
                let clean = raw.components(separatedBy: CharacterSet(charactersIn: "-—|")).first?.trimmingCharacters(in: .whitespacesAndNewlines) ?? ""
                if !clean.isEmpty && !companies.contains(clean) {
                    companies.append(clean)
                }
            }
        }
        return companies
    }

    // MARK: - 3. Candidate Achievements Extraction
    public static func extractCandidateAchievements(base: ResumeData, audit: CompetencyAuditReport?, maxItems: Int = 2) -> [String] {
        guard !base.experience.isEmpty else { return [] }

        let matchedTerms = (audit?.directMatches ?? []).map { $0.lowercased() }
        let metricPattern = "(\\d+%\\+?|\\d+x|\\b\\d+\\b|slashed|reduced|increased|boosted|accelerated|cut\\b|saved)"
        let metricRegex = try? NSRegularExpression(pattern: metricPattern, options: [.caseInsensitive])

        var scored: [(score: Int, text: String)] = []
        var seen = Set<String>()

        for exp in base.experience {
            for hl in exp.highlights {
                let clean = hl.trimmingCharacters(in: .whitespacesAndNewlines).trimmingCharacters(in: CharacterSet(charactersIn: "."))
                guard !clean.isEmpty && !seen.contains(clean.lowercased()) else { continue }
                seen.insert(clean.lowercased())

                var score = 0
                let hlLow = clean.lowercased()
                for term in matchedTerms where hlLow.contains(term) {
                    score += 3
                }
                if let regex = metricRegex {
                    let range = NSRange(clean.startIndex..., in: clean)
                    if regex.firstMatch(in: clean, options: [], range: range) != nil {
                        score += 2
                    }
                }
                scored.append((score, clean))
            }
        }

        scored.sort { $0.score > $1.score }
        return Array(scored.prefix(maxItems).map { $0.text })
    }

    // MARK: - 4. Candidate Collaboration Scope
    public static func getCandidateCollaborationScope(base: ResumeData) -> String {
        let allText = ([base.summary, base.rawText ?? ""].compactMap { $0 } + base.experience.map { "\($0.company) \($0.location ?? "") \($0.highlights.joined(separator: " "))" }).joined(separator: " ").lowercased()

        if ["europe", "european", "netherlands", "dutch", "germany", "london", "uk", "aveva", "maistering"].contains(where: { allText.contains($0) }) {
            return "distributed European and international engineering teams"
        } else if ["international", "global", "distributed", "remote"].contains(where: { allText.contains($0) }) {
            return "distributed, high-velocity engineering teams"
        } else {
            return "cross-functional product and engineering teams"
        }
    }

    // MARK: - 5. Contextual Highlights Tailoring (13 Inherent Competency Domains)
    public static func tailorExperienceHighlights(
        exp: ExperienceItem,
        audit: CompetencyAuditReport,
        targetRole: String,
        base: ResumeData
    ) -> [String] {
        let directMatchesLow = Set(audit.directMatches.map { $0.lowercased() })
        var tailored: [String] = []

        for h in exp.highlights {
            var cleanH = h.trimmingCharacters(in: .whitespacesAndNewlines)
            let hLow = cleanH.lowercased()

            // 1. Testing Pyramids & Quality
            if ["unit testing", "test automation", "tdd", "testing pyramid", "testing"].contains(where: { directMatchesLow.contains($0) }) {
                if ["karma", "cypress", "playwright", "jasmine", "testing"].contains(where: { hLow.contains($0) }) {
                    if directMatchesLow.contains("unit testing") && !hLow.contains("unit testing") {
                        cleanH = cleanH.replacingOccurrences(of: "Karma, Cypress, and Playwright", with: "Karma, Jasmine (unit testing), Cypress, and Playwright (e2e)")
                    } else if directMatchesLow.contains("unit") && !hLow.contains("unit") {
                        cleanH = cleanH.replacingOccurrences(
                            of: "(?i)testing strategy \\((?:unit,\\s*)?(?:integration,?\\s*)?(?:e2e)?\\)",
                            with: "frontend testing strategy across testing pyramids (unit, component, integration, and e2e)",
                            options: .regularExpression
                        )
                    }
                }
            }

            // 2. CI/CD & Build Optimization
            if ["ci/cd", "automation tools", "build pipelines", "high performance"].contains(where: { directMatchesLow.contains($0) }) {
                if ["nx monorepo", "build pipelines", "ci configuration", "25–35%", "25-35%"].contains(where: { hLow.contains($0) }) {
                    cleanH = cleanH.replacingOccurrences(
                        of: "(?i)restructuring build pipelines and ci configuration",
                        with: "restructuring CI/CD build pipelines and automation environments",
                        options: .regularExpression
                    )
                }
            }

            // 3. High-Level to Low-Level Modular Design & Reusable Libraries
            if ["design patterns", "low level design", "high level design", "modular ui", "reusable"].contains(where: { directMatchesLow.contains($0) }) {
                if ["widget", "ui libraries", "30–40%", "30-40%"].contains(where: { hLow.contains($0) }) {
                    cleanH = cleanH.replacingOccurrences(
                        of: "(?i)designed and migrated shared widget and ui libraries",
                        with: "Decomposed high-level architecture into reusable UI and widget libraries applying modular design patterns",
                        options: .regularExpression
                    )
                }
            }

            // 4. Web Services & Asynchronous Data Integration (AJAX, JSON, REST)
            if ["web services", "ajax", "json", "rest apis"].contains(where: { directMatchesLow.contains($0) }) {
                if ["gateway flow", "content security policy", "csp", "rest apis"].contains(where: { hLow.contains($0) }) {
                    if (directMatchesLow.contains("ajax") || directMatchesLow.contains("json")) && !hLow.contains("ajax") {
                        cleanH = cleanH.replacingOccurrences(
                            of: "(?i)authentication/gateway flow",
                            with: "secure web services platforms and authentication/gateway flow (REST APIs, AJAX, JSON)",
                            options: .regularExpression
                        )
                    }
                }
            }

            // 5. Supply Chain & Logistics Domain
            if ["supply chain", "supply chain management", "logistics"].contains(where: { directMatchesLow.contains($0) }) {
                if exp.company.lowercased().contains("aci logistix") || cleanH.lowercased().contains("logistix") || hLow.contains("legacy angularjs") {
                    if !cleanH.lowercased().contains("supply chain") {
                        cleanH = cleanH.replacingOccurrences(
                            of: "(?i)legacy angularjs modules",
                            with: "legacy AngularJS modules for enterprise supply chain and logistics platforms",
                            options: .regularExpression
                        )
                    }
                }
            }

            // 6. Agile (Scrum) & Work Estimation
            if ["agile", "scrum", "agile (scrum)", "estimation of work", "program planning"].contains(where: { directMatchesLow.contains($0) }) {
                if hLow.contains("agile") {
                    cleanH = cleanH.replacingOccurrences(
                        of: "(?i)followed agile/scrum practices,\\s*contributing to sprint planning",
                        with: "Practiced Agile (Scrum) methodology, actively participating in sprint planning, work estimation, and program execution",
                        options: .regularExpression
                    )
                }
            }

            // 7. Linux, Docker & Containerized Deployment Environments
            if ["docker", "docker compose", "linux", "containerization"].contains(where: { directMatchesLow.contains($0) }) {
                if ["build pipelines", "ci configuration", "ci/cd", "deployment"].contains(where: { hLow.contains($0) }) {
                    cleanH = cleanH.replacingOccurrences(
                        of: "(?i)restructuring (?:ci/cd )?build pipelines and (?:ci configuration|automation environments)",
                        with: "restructuring CI/CD build pipelines and containerized deployment workflows across Linux and Docker environments",
                        options: .regularExpression
                    )
                }
            }

            // 8. Object-Oriented Programming (OOP) & Reusable Component Design
            if ["oop", "object-oriented programming", "reusable component design", "reusable components"].contains(where: { directMatchesLow.contains($0) }) {
                if ["widget and ui libraries", "shared widget", "reusable ui"].contains(where: { hLow.contains($0) }) {
                    cleanH = cleanH.replacingOccurrences(
                        of: "(?i)(?:designed and migrated|decomposed high-level architecture into) (?:shared )?(?:widget and ui|reusable ui and widget) libraries",
                        with: "Architected reusable frontend modules, components, and shared UI libraries applying solid Object-Oriented Programming (OOP) principles",
                        options: .regularExpression
                    )
                }
            }

            // 9. REST API Integration with Backend Systems
            if ["rest api integration", "rest apis", "backend"].contains(where: { directMatchesLow.contains($0) }) {
                if hLow.contains("full-stack features involving angular and .net") {
                    cleanH = cleanH.replacingOccurrences(
                        of: "(?i)worked on full-stack features involving angular and \\.net",
                        with: "Integrated frontend applications with backend systems through robust REST APIs in an enterprise Angular and .NET environment",
                        options: .regularExpression
                    )
                }
            }

            // 10. Modern Angular (v20/21+ Paradigms) & Legacy Modernization
            if ["angular 21+", "angular 20+", "angular", "signals", "legacy codebase modernization", "legacy modernization", "state management"].contains(where: { directMatchesLow.contains($0) }) {
                if hLow.contains("lead angular migration") || hLow.contains("v15 to v20") {
                    cleanH = cleanH.replacingOccurrences(
                        of: "(?i)lead (?:enterprise )?angular migration of (?:mission-critical platform|entire large enterprise application) from v15 to (?:modern angular \\(v20/21\\+ paradigms\\)|v20)",
                        with: "Lead enterprise Angular migration of mission-critical platform from v15 to modern Angular, modernizing complex architectures where legacy and modern code coexisted with high stability and maintainability",
                        options: .regularExpression
                    )
                }
                if hLow.contains("legacy angularjs") {
                    cleanH = cleanH.replacingOccurrences(
                        of: "(?i)led migration of multiple legacy angularjs modules to angular \\(v14\\)",
                        with: "Led migration of multiple legacy AngularJS modules to modern Angular, improving runtime performance, component structure, and state management consistency",
                        options: .regularExpression
                    )
                }
            }

            // 11. Data Visualization, Dashboards & Charting (Highcharts / eCharts)
            let hasVizReq = ["echarts", "highcharts", "data visualization", "dashboards", "charts", "graphs", "interactive charts", "visualizations"].contains(where: {
                directMatchesLow.contains($0) || audit.transferableSkills.contains(where: { $0.lowercased().contains($0) })
            })
            if hasVizReq {
                if ["highcharts", "visualization", "widgets"].contains(where: { hLow.contains($0) }) {
                    cleanH = cleanH.replacingOccurrences(
                        of: "(?i)(?:creating|created|built) (?:reusable )?visualization widgets (?:using )?highcharts",
                        with: "Architected reusable, interactive data visualization widgets and telemetry dashboards using Highcharts (eCharts-compatible paradigms), rendering complex enterprise datasets with responsive cross-browser performance",
                        options: .regularExpression
                    )
                }
            }

            // 12. Technical Leadership, Mentorship & Architectural Governance
            let hasLeadReq = ["technical leadership", "mentorship", "mentoring", "architectural guidance", "coding standards", "architecture reviews"].contains(where: { directMatchesLow.contains($0) })
                || ["lead", "architect", "staff", "principal"].contains(where: { targetRole.lowercased().contains($0) })
            if hasLeadReq {
                if ["onboarding time", "modular frontend architecture", "abstraction boundaries"].contains(where: { hLow.contains($0) }) {
                    cleanH = cleanH.replacingOccurrences(
                        of: "(?i)refined and standardized modular frontend architecture and abstraction boundaries,\\s*reducing onboarding time for new developers and lowering long-term maintenance overhead",
                        with: "Provided technical leadership and architectural guidance, establishing modular frontend architecture, design patterns, and coding standards that lowered maintenance overhead and accelerated developer onboarding",
                        options: .regularExpression
                    )
                }
            }

            // 13. Component Architecture & Reusable Frameworks (React & Angular Parity)
            let hasReactReq = ["react", "component-based", "frontend frameworks"].contains(where: {
                directMatchesLow.contains($0) || audit.transferableSkills.contains(where: { $0.lowercased().contains("react") })
            })
            if hasReactReq {
                if ["decomposed high-level architecture", "reusable ui and widget libraries"].contains(where: { hLow.contains($0) }) {
                    if !cleanH.lowercased().contains("react") {
                        cleanH = cleanH.replacingOccurrences(
                            of: "(?i)reusable ui and widget libraries",
                            with: "reusable component libraries and shared UI frameworks (Angular & React component architecture principles)",
                            options: .regularExpression
                        )
                    }
                }
            }

            tailored.append(cleanH)
        }

        // Score highlights so the most aligned bullet points appear first
        tailored.sort { h1, h2 in
            let score1 = scoreHighlight(h1, audit: audit, directMatchesLow: directMatchesLow)
            let score2 = scoreHighlight(h2, audit: audit, directMatchesLow: directMatchesLow)
            return score1 > score2
        }

        return tailored
    }

    private static func scoreHighlight(_ text: String, audit: CompetencyAuditReport, directMatchesLow: Set<String>) -> Int {
        var score = 0
        let low = text.lowercased()

        for m in audit.directMatches where low.contains(m.lowercased()) {
            score += 10
        }
        if ["echarts", "highcharts", "data visualization", "dashboards", "charts"].contains(where: { directMatchesLow.contains($0) }) {
            if ["highcharts", "echarts", "visualization", "dashboard"].contains(where: { low.contains($0) }) {
                score += 50
            }
        }
        if ["technical leadership", "architecture", "lead", "architectural", "mentoring"].contains(where: { directMatchesLow.contains($0) }) {
            if ["technical leadership", "architected", "spearheaded", "ownership", "governance"].contains(where: { low.contains($0) }) {
                score += 40
            }
        }
        if low.contains("%") || low.contains("cut build") {
            score += 20
        }
        return score
    }

    // MARK: - 6. Dynamic Why Company Composition
    public static func composeWhyCompany(
        company: String?,
        targetRole: String,
        base: ResumeData
    ) -> String {
        let cleanComp = company?.trimmingCharacters(in: .whitespacesAndNewlines) ?? "your organization"
        let p1 = "\(cleanComp)'s commitment to building impactful, reliable software resonates strongly with my engineering philosophy. Building scalable, user-centric web platforms that handle complex workflows demands robust architectural foundations, deliberate performance optimization, and an unwavering focus on user experience."

        let collabScope = getCandidateCollaborationScope(base: base)
        let p2 = "Having led engineering initiatives across \(collabScope), I thrive in collaborative, high-autonomy environments that prioritize architectural clarity and cross-functional momentum. Joining \(cleanComp) presents an exceptional opportunity to bring my experience in modern reactive architectures to your engineering organization, driving high-impact solutions for your users."

        return "\(p1)\n\n\(p2)"
    }

    // MARK: - 7. Dynamic Why Fit Composition
    public static func composeWhyFit(
        company: String?,
        targetRole: String,
        base: ResumeData,
        audit: CompetencyAuditReport
    ) -> String {
        let cleanComp = company?.trimmingCharacters(in: .whitespacesAndNewlines) ?? "the organization"
        let topSkills = audit.directMatches.isEmpty ? "modern software architecture and engineering excellence" : audit.directMatches.prefix(3).joined(separator: ", ")
        let yearsExp = extractExperienceYears(base: base)
        let recentCompanies = extractRecentCompanies(base: base)
        let compContext = recentCompanies.isEmpty ? "Throughout my recent engineering engagements, " : "In my recent work with \(recentCompanies.prefix(2).joined(separator: " and ")), "
        let achievements = extractCandidateAchievements(base: base, audit: audit, maxItems: 2)
        let achieveStatement = achievements.isEmpty ? "I spearheaded platform modernizations, elevated technical governance, and accelerated delivery velocity." : "I demonstrated a proven track record delivering results: \(achievements.joined(separator: "; "))."
        let collabScope = getCandidateCollaborationScope(base: base)

        let p1 = "With over \(yearsExp) of hands-on software architecture and engineering leadership, I have developed deep domain expertise directly aligned with the technical objectives of the \(targetRole) position at \(cleanComp). \(compContext)\(achieveStatement) Collaborating across \(collabScope), I bring deep mastery in \(topSkills), with an unwavering focus on resilient, accessible, and high-performance engineering."

        return p1
    }

    // MARK: - 8. Primary Alignment Method (Faithful to generator_chain.py)
    public static func align(
        base: ResumeData,
        audit: CompetencyAuditReport,
        targetRole: String,
        company: String? = nil,
        documentType: String = "resume"
    ) -> ResumeData {
        let formattedRole = JobTitleFormatter.format(targetRole)
        let compDisplay = company?.trimmingCharacters(in: .whitespacesAndNewlines)
        let yearsExp = extractExperienceYears(base: base)
        let matchedKws = Set(audit.directMatches.map { $0.lowercased() })

        let hasLead = ["lead", "architect", "staff", "principal"].contains(where: { targetRole.lowercased().contains($0) })
        let hasViz = ["echarts", "highcharts", "data visualization", "dashboards", "charts", "graphs", "interactive charts"].contains(where: { matchedKws.contains($0) })

        let leadershipPhrase = hasLead ? " and technical leadership" : ""
        let vizPhrase = hasViz ? " and interactive data visualization dashboards" : ""
        let companyPhrase = (compDisplay != nil && !compDisplay!.isEmpty) ? " for \(compDisplay!)" : ""

        let topMatches = audit.directMatches.isEmpty ? "Scalable Architecture and Engineering Excellence" : audit.directMatches.prefix(4).joined(separator: ", ")
        let achievements = extractCandidateAchievements(base: base, audit: audit, maxItems: 2)
        let achievePhrase = achievements.isEmpty ? "" : " Proven track record: \(achievements.joined(separator: "; "))."
        let collabScope = getCandidateCollaborationScope(base: base)

        let isDutch = ["netherlands", "dutch", "utrecht", "amsterdam", "groningen", "den haag", "the hague", "duo", "dienst uitvoering onderwijs", "nederland", "rijksoverheid"].contains(where: {
            (compDisplay?.lowercased().contains($0) == true) || audit.directMatches.contains(where: { $0.lowercased().contains($0) })
        })

        let tailoredSummary: String
        if isDutch {
            tailoredSummary = "Accomplished \(formattedRole) with \(yearsExp) of proven track record designing scalable, maintainable enterprise web applications and modernizing complex codebases. Deep specialization in modern Angular, clean component structure, and state management. Proven experience collaborating across European distributed teams (including Netherlands enterprise partner Maistering B.V.), adept at bridging legacy code with modern Angular standards\(companyPhrase)."
        } else if documentType == "cv" {
            let companyTarget = (compDisplay != nil && !compDisplay!.isEmpty) ? " targeting \(compDisplay!)'s ecosystem" : ""
            tailoredSummary = "Distinguished \(formattedRole) with \(yearsExp) of engineering leadership designing high-performance, reliable, and accessible enterprise software platforms\(leadershipPhrase)\(vizPhrase)\(companyTarget). Deep technical mastery across \(topMatches).\(achievePhrase) Substantial experience collaborating with \(collabScope). Adept at technical governance, cross-functional mentoring, and executing production-grade architecture."
        } else {
            tailoredSummary = "Accomplished \(formattedRole) with \(yearsExp) of proven track record designing and architecting high-scale enterprise applications\(leadershipPhrase)\(vizPhrase). Deep specialization in \(topMatches).\(achievePhrase) Adept at technical governance, driving system architecture, and delivering high-performance user experiences\(companyPhrase)."
        }

        // Dynamic Tagline
        var tagParts: [String] = []
        if hasLead {
            tagParts.append("\(formattedRole) Architecture")
        } else {
            tagParts.append("Enterprise Architecture")
        }

        if matchedKws.contains(where: { $0.contains("angular") }) && matchedKws.contains(where: { $0.contains("react") }) {
            tagParts.append("Angular & Component Architecture")
        } else if matchedKws.contains(where: { $0.contains("angular") }) {
            tagParts.append("Angular & Modern Web Systems")
        }

        if hasViz {
            tagParts.append("Data Visualization (Highcharts/eCharts)")
        }
        if matchedKws.contains(where: { $0.contains("nx") || $0.contains("monorepo") }) {
            tagParts.append("Nx Monorepos")
        }
        let tagline = tagParts.count >= 2 ? tagParts.joined(separator: " • ") : "\(formattedRole) • Scalable UI & Architecture"

        // Tailor Highlights for all employers
        var tailoredExperiences: [ExperienceItem] = []
        for exp in base.experience {
            var expCopy = exp
            expCopy.highlights = tailorExperienceHighlights(exp: exp, audit: audit, targetRole: targetRole, base: base)
            if documentType == "cv" && (expCopy.scope == nil || expCopy.scope!.isEmpty) {
                let firstHl = expCopy.highlights.first ?? "delivering enterprise software solutions"
                let cleanHl = firstHl.lowercased()
                expCopy.scope = "\(expCopy.role) at \(expCopy.company), responsible for \(cleanHl) and engineering governance across distributed teams."
            }
            tailoredExperiences.append(expCopy)
        }

        // Skills Reorganization & Inherent Fundamentals
        var newSkills: [String: [String]] = [:]
        if hasViz {
            newSkills["Data Visualization & Dashboards"] = [
                "Highcharts (eCharts-Compatible)",
                "Interactive Dashboards & Telemetry",
                "Complex Dataset Rendering",
                "Reusable Chart Widgets"
            ]
        }

        for (cat, skills) in base.skills {
            var enriched = skills
            let catLow = cat.lowercased()

            if ["frontend", "architecture", "framework", "web", "technical"].contains(where: { catLow.contains($0) }) {
                if matchedKws.contains("html5") && !enriched.contains(where: { $0.lowercased().contains("html5") }) {
                    enriched.append("HTML5 & CSS3")
                }
                if (matchedKws.contains("css grid") || matchedKws.contains("flexbox")) && !enriched.contains(where: { $0.lowercased().contains("grid") || $0.lowercased().contains("flexbox") }) {
                    enriched.append("CSS Grid & Flexbox Layouts")
                }
                if ["responsive ui", "adaptive ui", "responsive web design"].contains(where: { matchedKws.contains($0) }) && !enriched.contains(where: { $0.lowercased().contains("responsive") }) {
                    enriched.append("Responsive & Adaptive UI Development")
                }
                if ["bundle optimization", "lazy loading", "performance optimization"].contains(where: { matchedKws.contains($0) }) && !enriched.contains(where: { $0.lowercased().contains("bundle") || $0.lowercased().contains("lazy") }) {
                    enriched.append("Bundle Optimization & Lazy Loading")
                }
                if (matchedKws.contains("ajax") || matchedKws.contains("json")) && !enriched.contains(where: { $0.lowercased().contains("ajax") || $0.lowercased().contains("json") }) {
                    enriched.append("AJAX & JSON Data Integration")
                }
                if matchedKws.contains("design patterns") && !enriched.contains(where: { $0.lowercased().contains("design pattern") }) {
                    enriched.append("Software Design Patterns")
                }
                if ["oop", "object-oriented programming", "reusable component design", "reusable components"].contains(where: { matchedKws.contains($0) }) && !enriched.contains(where: { $0.lowercased().contains("oop") || $0.lowercased().contains("reusable component") }) {
                    enriched.append("Reusable Component Design & OOP Principles")
                }
                if ["angular 21+", "angular 20+"].contains(where: { matchedKws.contains($0) }) && !enriched.contains(where: { $0.contains("21+") || $0.contains("20+") }) {
                    enriched.append("Angular 21+ (Modern Signals & Standalone Components)")
                }
            }

            if ["testing", "state", "quality"].contains(where: { catLow.contains($0) }) {
                if matchedKws.contains("unit testing") && !enriched.contains(where: { $0.lowercased().contains("unit testing") }) {
                    enriched.append("Unit Testing (Karma/Jasmine)")
                }
                if matchedKws.contains("test automation") && !enriched.contains(where: { $0.lowercased().contains("test automation") }) {
                    enriched.append("Test Automation (Cypress/Playwright)")
                }
            }

            if catLow.contains("tooling") || catLow.contains("devops") || (catLow.contains("platform") && !catLow.contains("mobile")) {
                if ["docker", "docker compose", "linux"].contains(where: { matchedKws.contains($0) }) && !enriched.contains(where: { $0.lowercased().contains("docker") || $0.lowercased().contains("linux") }) {
                    enriched.append("Linux & Docker Environments (Docker Compose)")
                }
                if ["rest api integration", "web services", "rest apis", "web apis"].contains(where: { matchedKws.contains($0) }) && !enriched.contains(where: { $0.lowercased().contains("rest api") }) {
                    enriched.append("REST API Integration & Backend Systems")
                }
                if matchedKws.contains("websockets") && !enriched.contains(where: { $0.lowercased().contains("websocket") }) {
                    enriched.append("WebSockets & Real-time Integration")
                }
            }

            if ["working", "methodology", "practices", "ways"].contains(where: { catLow.contains($0) }) {
                if ["technical leadership", "mentorship", "mentoring", "architectural guidance"].contains(where: { matchedKws.contains($0) }) && !enriched.contains(where: { $0.lowercased().contains("leadership") }) {
                    enriched.insert("Technical Leadership & Mentoring", at: 0)
                }
                if ["code reviews", "engineering best practices", "coding standards"].contains(where: { matchedKws.contains($0) }) && !enriched.contains(where: { $0.lowercased().contains("governance") || $0.lowercased().contains("standards") }) {
                    enriched.append("Architectural Governance & Standards")
                }
            }

            // Sort so matched skills appear first
            let sorted = enriched.sorted { s1, s2 in
                let m1 = matchedKws.contains(where: { s1.lowercased().contains($0) })
                let m2 = matchedKws.contains(where: { s2.lowercased().contains($0) })
                if m1 && !m2 { return true }
                if !m1 && m2 { return false }
                return false
            }
            newSkills[cat] = sorted
        }

        var result = base
        result.title = formattedRole
        result.tagline = tagline
        result.summary = tailoredSummary
        result.targetRole = formattedRole
        result.targetCompany = compDisplay
        result.documentType = documentType
        result.experience = tailoredExperiences
        result.skills = newSkills

        if documentType == "cv" {
            result.whyCompany = composeWhyCompany(company: compDisplay, targetRole: targetRole, base: base)
            result.whyFit = composeWhyFit(company: compDisplay, targetRole: targetRole, base: base, audit: audit)
        }

        return result
    }
}
