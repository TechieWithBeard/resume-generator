import Foundation

public enum HiringNoteGenerator {
    public static func generate(
        resume: ResumeData,
        targetRole: String,
        company: String? = nil,
        audit: CompetencyAuditReport? = nil
    ) -> String {
        let comp = company?.trimmingCharacters(in: .whitespacesAndNewlines) ?? "your organization"
        let role = JobTitleFormatter.format(targetRole)
        let name = resume.name

        let yearsExp = HeuristicResumeAligner.extractExperienceYears(base: resume)
        let yearsPhrase = (yearsExp.contains("+") || yearsExp.contains("year")) ? "With over \(yearsExp) of engineering experience" : "With \(yearsExp) engineering experience"
        let collabScope = HeuristicResumeAligner.getCandidateCollaborationScope(base: resume)
        let achievements = HeuristicResumeAligner.extractCandidateAchievements(base: resume, audit: audit, maxItems: 2)

        let matchedStr: String
        if let direct = audit?.directMatches, !direct.isEmpty {
            matchedStr = direct.prefix(3).joined(separator: ", ")
        } else {
            matchedStr = "modern software architecture and reactive web platforms"
        }

        var lines: [String] = []
        lines.append("Hi \(comp) Hiring Team,")
        lines.append("")
        lines.append("I am writing to express my strong enthusiasm for the \(role) role at \(comp). I am particularly drawn to \(comp)'s engineering culture, technical ambition, and focus on high-velocity innovation, architectural rigor, and user experience.")
        lines.append("")

        if !achievements.isEmpty {
            let achieveText = achievements.joined(separator: "; ")
            lines.append("\(yearsPhrase), my track record centers on delivering verified, high-impact solutions — including \(achieveText). Having collaborated closely across \(collabScope), I bring deep hands-on mastery in \(matchedStr).")
        } else if let firstExp = resume.experience.first, let firstHl = firstExp.highlights.first {
            lines.append("\(yearsPhrase), my background centers on delivering robust, high-performance software systems — including \(firstHl). Having collaborated closely across \(collabScope), I bring deep hands-on mastery in \(matchedStr).")
        } else {
            lines.append("\(yearsPhrase), my background centers on architecting resilient, accessible web platforms at enterprise scale across distributed engineering teams.")
        }

        lines.append("")
        lines.append("What excites me most about \(comp) is the opportunity to solve meaningful scale challenges while upholding rigorous code quality and developer velocity. I would love to bring this high-ownership mindset to your team.")
        lines.append("")
        lines.append("Thank you for your time and consideration. I would welcome the opportunity to connect and discuss how my background aligns with your engineering goals.")
        lines.append("")
        lines.append("Best regards,")
        lines.append(name)

        var contacts: [String] = []
        if let email = resume.email, !email.isEmpty { contacts.append(email) }
        if let li = resume.linkedin, !li.isEmpty {
            let cleanLi = li.contains("linkedin.com") ? li : "linkedin.com/in/\(li.trimmingCharacters(in: CharacterSet(charactersIn: "/")))"
            contacts.append(cleanLi)
        }
        if let port = resume.portfolio, !port.isEmpty { contacts.append(port) }

        if !contacts.isEmpty {
            lines.append(contacts.joined(separator: " • "))
        }

        return lines.joined(separator: "\n")
    }
}
