import Foundation

public enum HiringNoteGenerator {
    public static func generate(
        resume: ResumeData,
        targetRole: String,
        company: String? = nil
    ) -> String {
        let comp = company ?? "your organization"
        let role = JobTitleFormatter.format(targetRole)
        let name = resume.name

        var lines: [String] = []
        lines.append("Hi \(comp) Hiring Team,")
        lines.append("")
        lines.append("I am writing to express my strong enthusiasm for the \(role) role at \(comp). Having followed \(comp)'s engineering footprint and product mission, I am particularly drawn to your focus on technical rigor, scalable software architecture, and modern developer velocity.")
        lines.append("")

        if let firstExp = resume.experience.first {
            let metricHighlight = firstExp.highlights.first(where: { $0.contains("%") || $0.contains("monorepo") || $0.contains("migration") }) ?? firstExp.highlights.first ?? "delivering scalable enterprise architectures"
            lines.append("With 8+ years of engineering experience, my recent work centers on high-impact frontend initiatives — including: \(metricHighlight). Collaborating across distributed international teams, I bring deep hands-on mastery in Angular, TypeScript, and modern component architecture.")
        } else {
            lines.append("With 8+ years of engineering experience, my recent work centers on architecting resilient, accessible web platforms at enterprise scale across distributed engineering teams.")
        }

        lines.append("")
        lines.append("What excites me most about \(comp) is the opportunity to solve meaningful scale challenges while upholding rigorous code quality and architectural standards. I would welcome the opportunity to discuss how my background aligns with your engineering goals.")
        lines.append("")
        lines.append("Best regards,")
        lines.append(name)
        if let email = resume.email, !email.isEmpty {
            lines.append(email)
        }
        if let li = resume.linkedin, !li.isEmpty {
            lines.append(li)
        }

        return lines.joined(separator: "\n")
    }
}
