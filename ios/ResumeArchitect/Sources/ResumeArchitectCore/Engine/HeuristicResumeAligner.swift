import Foundation

public enum HeuristicResumeAligner {
    public static func align(
        base: ResumeData,
        audit: CompetencyAuditReport,
        targetRole: String,
        company: String? = nil,
        documentType: String = "resume"
    ) -> ResumeData {
        let matchedKws = Set((audit.directMatches + audit.transferableSkills).map { $0.lowercased() })
        let formattedRole = JobTitleFormatter.format(targetRole)
        let compDisplay = company?.trimmingCharacters(in: .whitespacesAndNewlines)

        // 1. Dynamic Executive Summary
        let targetText: String
        if let comp = compDisplay, !comp.isEmpty {
            targetText = "\(formattedRole) role at \(comp)"
        } else {
            targetText = "\(formattedRole) positions"
        }

        var summaryParts: [String] = []
        summaryParts.append("Results-driven \(formattedRole) with 8+ years of engineering experience architecting scalable, high-performance, and responsive enterprise web applications.")

        if matchedKws.contains(where: { $0.contains("lead") || $0.contains("architect") || $0.contains("governance") }) {
            summaryParts.append("Proven technical leader with a track record of driving frontend architecture, code quality standards, and cross-functional mentorship across distributed engineering teams.")
        } else {
            summaryParts.append("Proven track record of owning frontend architecture end-to-end — from enterprise monorepos and design systems to comprehensive testing pyramids.")
        }

        if matchedKws.contains(where: { $0.contains("echart") || $0.contains("visualization") || $0.contains("dashboard") }) {
            summaryParts.append("Specialized in data-driven user experiences and interactive data visualization dashboards (Highcharts/eCharts) delivering real-time telemetry and complex data insights.")
        }

        summaryParts.append("Committed to engineering excellence, Core Web Vitals optimization, and high developer velocity tailored for \(targetText).")
        let generatedSummary = summaryParts.joined(separator: " ")

        // 2. Tagline
        var tagParts: [String] = []
        let roleLow = targetRole.lowercased()
        if roleLow.contains("lead") || roleLow.contains("architect") || roleLow.contains("staff") || roleLow.contains("principal") {
            tagParts.append("\(formattedRole) Architecture")
        } else {
            tagParts.append("Enterprise Architecture")
        }

        if matchedKws.contains(where: { $0.contains("angular") }) && matchedKws.contains(where: { $0.contains("react") }) {
            tagParts.append("Angular & Component Architecture")
        } else if matchedKws.contains(where: { $0.contains("angular") }) {
            tagParts.append("Angular & Modern Web Systems")
        }

        if matchedKws.contains(where: { $0.contains("echart") || $0.contains("visualization") || $0.contains("dashboard") }) {
            tagParts.append("Data Visualization (Highcharts/eCharts)")
        }

        if matchedKws.contains(where: { $0.contains("nx") || $0.contains("monorepo") }) {
            tagParts.append("Nx Monorepos")
        }

        let tagline = tagParts.count >= 2 ? tagParts.joined(separator: " • ") : "\(formattedRole) • Scalable UI & Architecture"

        // 3. Tailor Experiences
        var tailoredExperiences: [ExperienceItem] = []
        for exp in base.experience {
            var expCopy = exp
            var tailoredHighlights: [String] = []

            for hl in exp.highlights {
                var tailored = hl

                // Data visualization refinement
                if hl.lowercased().contains("highcharts") || hl.lowercased().contains("visualization") {
                    if matchedKws.contains(where: { $0.contains("echart") || $0.contains("visualization") || $0.contains("dashboard") }) {
                        tailored = "Architected reusable, interactive data visualization widgets and telemetry dashboards using Highcharts (eCharts-compatible paradigms), providing real-time data inspection for enterprise users."
                    }
                }

                // Nx Monorepo / CI/CD & Linux/Docker
                if hl.lowercased().contains("nx monorepo") {
                    if matchedKws.contains(where: { $0.contains("docker") || $0.contains("linux") }) {
                        tailored = "Took full ownership of a large enterprise Nx monorepo supporting 5+ Angular applications in Linux and Docker containerized environments — restructuring build pipelines and CI configuration to cut build and test times by 25–35%."
                    }
                }

                // Shared UI & OOP Reusable Component Design
                if hl.lowercased().contains("shared widget") || hl.lowercased().contains("shared ui") {
                    if matchedKws.contains(where: { $0.contains("oop") || $0.contains("reusable component") }) {
                        tailored = "Designed and migrated modular shared UI component libraries applying Object-Oriented Programming (OOP) and atomic design principles, cutting duplicated frontend code by 30–40%."
                    }
                }

                tailoredHighlights.append(tailored)
            }

            // Rank highlights: prioritize data viz, leadership, and architecture bullets to the top
            tailoredHighlights.sort { h1, h2 in
                let score1 = scoreHighlight(h1, matchedKws: matchedKws)
                let score2 = scoreHighlight(h2, matchedKws: matchedKws)
                return score1 > score2
            }

            expCopy.highlights = tailoredHighlights
            tailoredExperiences.append(expCopy)
        }

        // 4. Enriched Skills Map
        var enrichedSkills: [String: [String]] = [:]

        // Architecture
        var archSkills: [String] = ["Angular", "TypeScript", "JavaScript", "Nx Monorepos", "Modular UI Architecture", "Design Systems"]
        if matchedKws.contains(where: { $0.contains("react") }) {
            archSkills.insert("React (Component-based architecture)", at: 1)
        }
        if matchedKws.contains(where: { $0.contains("oop") }) {
            archSkills.append("Object-Oriented Component Design (OOP)")
        }
        if matchedKws.contains(where: { $0.contains("css grid") || $0.contains("flexbox") || $0.contains("scss") }) {
            archSkills.append("Responsive UI (CSS Grid & Flexbox)")
        }
        enrichedSkills["Frontend Engineering & Architecture"] = archSkills

        // Data Visualization (if relevant)
        if matchedKws.contains(where: { $0.contains("echart") || $0.contains("highcharts") || $0.contains("visualization") || $0.contains("dashboard") }) {
            enrichedSkills["Data Visualization & Dashboards"] = [
                "Interactive Data Visualization", "Highcharts (eCharts compatible)", "Telemetry Dashboards", "Complex Dataset Visualization"
            ]
        }

        // State & Testing
        enrichedSkills["State Management & Testing"] = [
            "NgRx & Reactive Data Flow", "Playwright E2E Testing", "Cypress", "Karma & Jasmine Unit Testing", "Test Automation"
        ]

        // Platform & DevOps
        var platformSkills: [String] = ["Git", "CI/CD Pipelines", "Azure DevOps", "REST APIs", "Webpack & Vite"]
        if matchedKws.contains(where: { $0.contains("docker") || $0.contains("linux") }) {
            platformSkills.insert("Linux & Docker Environments (Docker Compose)", at: 2)
        }
        if matchedKws.contains(where: { $0.contains("websocket") }) {
            platformSkills.append("WebSockets & Real-time Integration")
        }
        enrichedSkills["Platform, DevOps & Tooling"] = platformSkills

        // Ways of Working & Leadership
        var waysSkills: [String] = ["Agile (Scrum)", "European Enterprise Delivery", "Cross-Functional Collaboration"]
        if matchedKws.contains(where: { $0.contains("lead") || $0.contains("mentor") || $0.contains("guidance") }) {
            waysSkills.insert("Technical Leadership & Mentoring", at: 0)
        }
        if matchedKws.contains(where: { $0.contains("code review") || $0.contains("best practices") }) {
            waysSkills.append("Code Reviews & Architectural Governance")
        }
        enrichedSkills["Ways of Working & Leadership"] = waysSkills

        var result = base
        result.title = formattedRole
        result.tagline = tagline
        result.summary = generatedSummary
        result.targetRole = formattedRole
        result.targetCompany = compDisplay
        result.documentType = documentType
        result.experience = tailoredExperiences
        result.skills = enrichedSkills

        return result
    }

    private static func scoreHighlight(_ text: String, matchedKws: Set<String>) -> Int {
        var score = 0
        let low = text.lowercased()

        if low.contains("visualization") || low.contains("echarts") || low.contains("highcharts") {
            score += 50
        }
        if low.contains("lead") || low.contains("ownership") || low.contains("architect") {
            score += 40
        }
        if low.contains("migration") || low.contains("monorepo") {
            score += 30
        }
        if low.contains("%") || low.contains("cut build") {
            score += 20
        }

        for kw in matchedKws where low.contains(kw) {
            score += 10
        }

        return score
    }
}
