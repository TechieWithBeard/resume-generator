import Foundation

public struct Availability: Codable, Equatable, Sendable {
    public var status: String?
    public var target: String?
    public var note: String?

    public init(status: String? = nil, target: String? = nil, note: String? = nil) {
        self.status = status
        self.target = target
        self.note = note
    }
}

public struct ExperienceItem: Codable, Identifiable, Equatable, Sendable {
    public var id: String { "\(company)-\(role)-\(period)" }
    public var role: String
    public var company: String
    public var period: String
    public var location: String?
    public var highlights: [String]
    public var scope: String?
    public var technologies: [String]

    public init(
        role: String,
        company: String,
        period: String,
        location: String? = nil,
        highlights: [String] = [],
        scope: String? = nil,
        technologies: [String] = []
    ) {
        self.role = role
        self.company = company
        self.period = period
        self.location = location
        self.highlights = highlights
        self.scope = scope
        self.technologies = technologies
    }
}

public struct EducationItem: Codable, Identifiable, Equatable, Sendable {
    public var id: String { "\(institution)-\(degree)" }
    public var degree: String
    public var institution: String
    public var period: String

    public init(degree: String, institution: String, period: String) {
        self.degree = degree
        self.institution = institution
        self.period = period
    }
}

public struct ProjectItem: Codable, Identifiable, Equatable, Sendable {
    public var id: String { name }
    public var name: String
    public var description: String
    public var technologies: [String]
    public var role: String?
    public var period: String?
    public var url: String?

    public init(
        name: String,
        description: String,
        technologies: [String] = [],
        role: String? = nil,
        period: String? = nil,
        url: String? = nil
    ) {
        self.name = name
        self.description = description
        self.technologies = technologies
        self.role = role
        self.period = period
        self.url = url
    }
}

public struct CertificationItem: Codable, Identifiable, Equatable, Sendable {
    public var id: String { "\(issuer)-\(name)" }
    public var name: String
    public var issuer: String
    public var year: String?
    public var date: String?
    public var credentialId: String?
    public var url: String?

    enum CodingKeys: String, CodingKey {
        case name, issuer, year, date, url
        case credentialId = "credential_id"
    }

    public init(
        name: String,
        issuer: String,
        year: String? = nil,
        date: String? = nil,
        credentialId: String? = nil,
        url: String? = nil
    ) {
        self.name = name
        self.issuer = issuer
        self.year = year
        self.date = date
        self.credentialId = credentialId
        self.url = url
    }
}

public struct ResumeData: Codable, Identifiable, Equatable, Sendable {
    public var id: String { "\(name)-\(title)" }
    public var name: String
    public var title: String
    public var tagline: String?
    public var location: String?
    public var email: String?
    public var phone: String?
    public var linkedin: String?
    public var github: String?
    public var portfolio: String?
    public var summary: String
    public var availability: Availability?
    public var experience: [ExperienceItem]
    public var education: [EducationItem]
    public var skills: [String: [String]]
    public var projects: [ProjectItem]
    public var certifications: [CertificationItem]
    public var publications: [String]
    public var documentType: String
    public var targetRole: String?
    public var targetCompany: String?
    public var whyCompany: String?
    public var whyFit: String?
    public var rawText: String?

    enum CodingKeys: String, CodingKey {
        case name, title, tagline, location, email, phone, linkedin, github, portfolio
        case summary, availability, experience, education, skills, projects
        case certifications, publications
        case documentType = "document_type"
        case targetRole = "target_role"
        case targetCompany = "target_company"
        case whyCompany = "why_company"
        case whyFit = "why_fit"
        case rawText = "raw_text"
    }

    public init(
        name: String,
        title: String,
        tagline: String? = nil,
        location: String? = nil,
        email: String? = nil,
        phone: String? = nil,
        linkedin: String? = nil,
        github: String? = nil,
        portfolio: String? = nil,
        summary: String = "",
        availability: Availability? = nil,
        experience: [ExperienceItem] = [],
        education: [EducationItem] = [],
        skills: [String: [String]] = [:],
        projects: [ProjectItem] = [],
        certifications: [CertificationItem] = [],
        publications: [String] = [],
        documentType: String = "resume",
        targetRole: String? = nil,
        targetCompany: String? = nil,
        whyCompany: String? = nil,
        whyFit: String? = nil,
        rawText: String? = nil
    ) {
        self.name = name
        self.title = title
        self.tagline = tagline
        self.location = location
        self.email = email
        self.phone = phone
        self.linkedin = linkedin
        self.github = github
        self.portfolio = portfolio
        self.summary = summary
        self.availability = availability
        self.experience = experience
        self.education = education
        self.skills = skills
        self.projects = projects
        self.certifications = certifications
        self.publications = publications
        self.documentType = documentType
        self.targetRole = targetRole
        self.targetCompany = targetCompany
        self.whyCompany = whyCompany
        self.whyFit = whyFit
        self.rawText = rawText
    }
}

public struct JobInput: Codable, Equatable, Sendable {
    public var jobDescription: String?
    public var targetTitle: String?
    public var documentType: String
    public var strictOnePage: Bool
    public var humanGuidance: [String: String]?

    enum CodingKeys: String, CodingKey {
        case jobDescription = "job_description"
        case targetTitle = "target_title"
        case documentType = "document_type"
        case strictOnePage = "strict_one_page"
        case humanGuidance = "human_guidance"
    }

    public init(
        jobDescription: String? = nil,
        targetTitle: String? = nil,
        documentType: String = "resume",
        strictOnePage: Bool = false,
        humanGuidance: [String: String]? = nil
    ) {
        self.jobDescription = jobDescription
        self.targetTitle = targetTitle
        self.documentType = documentType
        self.strictOnePage = strictOnePage
        self.humanGuidance = humanGuidance
    }

    public init(from decoder: Decoder) throws {
        let c = try decoder.container(keyedBy: CodingKeys.self)
        self.jobDescription = try c.decodeIfPresent(String.self, forKey: .jobDescription)
        self.targetTitle = try c.decodeIfPresent(String.self, forKey: .targetTitle)
        self.documentType = try c.decodeIfPresent(String.self, forKey: .documentType) ?? "resume"
        self.strictOnePage = try c.decodeIfPresent(Bool.self, forKey: .strictOnePage) ?? false
        self.humanGuidance = try c.decodeIfPresent([String: String].self, forKey: .humanGuidance)
    }
}

public struct AlignmentAuditItem: Codable, Equatable, Sendable {
    public var check: String
    public var status: String // "PASSED", "WARNING", "FAILED"
    public var details: String

    public init(check: String, status: String, details: String) {
        self.check = check
        self.status = status
        self.details = details
    }
}

public struct CompetencyAuditReport: Codable, Equatable, Sendable {
    public var matchScore: Int
    public var isLowMatch: Bool
    public var targetRole: String
    public var directMatches: [String]
    public var transferableSkills: [String]
    public var unmatchedSkills: [String]
    public var alignmentStrategy: String
    public var antiHallucinationAudit: [AlignmentAuditItem]
    public var overallStatus: String

    enum CodingKeys: String, CodingKey {
        case matchScore = "match_score"
        case isLowMatch = "is_low_match"
        case targetRole = "target_role"
        case directMatches = "direct_matches"
        case transferableSkills = "transferable_skills"
        case unmatchedSkills = "unmatched_skills"
        case alignmentStrategy = "alignment_strategy"
        case antiHallucinationAudit = "anti_hallucination_audit"
        case overallStatus = "overall_status"
    }

    public init(
        matchScore: Int = 0,
        isLowMatch: Bool = false,
        targetRole: String = "",
        directMatches: [String] = [],
        transferableSkills: [String] = [],
        unmatchedSkills: [String] = [],
        alignmentStrategy: String = "",
        antiHallucinationAudit: [AlignmentAuditItem] = [],
        overallStatus: String = "PASSED"
    ) {
        self.matchScore = matchScore
        self.isLowMatch = isLowMatch
        self.targetRole = targetRole
        self.directMatches = directMatches
        self.transferableSkills = transferableSkills
        self.unmatchedSkills = unmatchedSkills
        self.alignmentStrategy = alignmentStrategy
        self.antiHallucinationAudit = antiHallucinationAudit
        self.overallStatus = overallStatus
    }
}

public struct DimensionScore: Codable, Equatable, Sendable {
    public var score: Int
    public var maxScore: Int
    public var status: String
    public var findings: [String]

    enum CodingKeys: String, CodingKey {
        case score
        case maxScore = "max_score"
        case status, findings
    }

    public init(score: Int, maxScore: Int, status: String, findings: [String]) {
        self.score = score
        self.maxScore = maxScore
        self.status = status
        self.findings = findings
    }
}

public struct ResumeScoreReport: Codable, Equatable, Sendable {
    public var overallScore: Int
    public var grade: String
    public var dimensionScores: [String: DimensionScore]
    public var keyRecommendations: [String]

    enum CodingKeys: String, CodingKey {
        case overallScore = "overall_score"
        case grade
        case dimensionScores = "dimension_scores"
        case keyRecommendations = "key_recommendations"
    }

    public init(
        overallScore: Int,
        grade: String,
        dimensionScores: [String: DimensionScore] = [:],
        keyRecommendations: [String] = []
    ) {
        self.overallScore = overallScore
        self.grade = grade
        self.dimensionScores = dimensionScores
        self.keyRecommendations = keyRecommendations
    }
}

public struct TemplateConfig: Codable, Equatable, Sendable {
    public var templateId: String
    public var primaryColor: String
    public var accentColor: String
    public var textColor: String
    public var fontFamily: String
    public var fontSize: String
    public var lineHeight: String
    public var density: String // "compact", "normal", "comfortable"
    public var headerLayout: String // "left", "center", "split"
    public var showTagline: Bool
    public var showIcons: Bool
    public var showProjects: Bool
    public var showCertifications: Bool
    public var showEducation: Bool
    public var strictOnePage: Bool
    public var customCss: String?

    enum CodingKeys: String, CodingKey {
        case templateId = "template_id"
        case primaryColor = "primary_color"
        case accentColor = "accent_color"
        case textColor = "text_color"
        case fontFamily = "font_family"
        case fontSize = "font_size"
        case lineHeight = "line_height"
        case density
        case headerLayout = "header_layout"
        case showTagline = "show_tagline"
        case showIcons = "show_icons"
        case showProjects = "show_projects"
        case showCertifications = "show_certifications"
        case showEducation = "show_education"
        case strictOnePage = "strict_one_page"
        case customCss = "custom_css"
    }

    public init(
        templateId: String = "modern",
        primaryColor: String = "#0f172a",
        accentColor: String = "#0284c7",
        textColor: String = "#1e293b",
        fontFamily: String = "-apple-system, BlinkMacSystemFont, \"Segoe UI\", Roboto, sans-serif",
        fontSize: String = "13px",
        lineHeight: String = "1.46",
        density: String = "normal",
        headerLayout: String = "left",
        showTagline: Bool = true,
        showIcons: Bool = true,
        showProjects: Bool = true,
        showCertifications: Bool = true,
        showEducation: Bool = true,
        strictOnePage: Bool = false,
        customCss: String? = nil
    ) {
        self.templateId = templateId
        self.primaryColor = primaryColor
        self.accentColor = accentColor
        self.textColor = textColor
        self.fontFamily = fontFamily
        self.fontSize = fontSize
        self.lineHeight = lineHeight
        self.density = density
        self.headerLayout = headerLayout
        self.showTagline = showTagline
        self.showIcons = showIcons
        self.showProjects = showProjects
        self.showCertifications = showCertifications
        self.showEducation = showEducation
        self.strictOnePage = strictOnePage
        self.customCss = customCss
    }

    public init(from decoder: Decoder) throws {
        let c = try decoder.container(keyedBy: CodingKeys.self)
        self.templateId = try c.decodeIfPresent(String.self, forKey: .templateId) ?? "modern"
        self.primaryColor = try c.decodeIfPresent(String.self, forKey: .primaryColor) ?? "#0f172a"
        self.accentColor = try c.decodeIfPresent(String.self, forKey: .accentColor) ?? "#0284c7"
        self.textColor = try c.decodeIfPresent(String.self, forKey: .textColor) ?? "#1e293b"
        self.fontFamily = try c.decodeIfPresent(String.self, forKey: .fontFamily) ?? "-apple-system, BlinkMacSystemFont, \"Segoe UI\", Roboto, sans-serif"
        self.fontSize = try c.decodeIfPresent(String.self, forKey: .fontSize) ?? "13px"
        self.lineHeight = try c.decodeIfPresent(String.self, forKey: .lineHeight) ?? "1.46"
        self.density = try c.decodeIfPresent(String.self, forKey: .density) ?? "normal"
        self.headerLayout = try c.decodeIfPresent(String.self, forKey: .headerLayout) ?? "left"
        self.showTagline = try c.decodeIfPresent(Bool.self, forKey: .showTagline) ?? true
        self.showIcons = try c.decodeIfPresent(Bool.self, forKey: .showIcons) ?? true
        self.showProjects = try c.decodeIfPresent(Bool.self, forKey: .showProjects) ?? true
        self.showCertifications = try c.decodeIfPresent(Bool.self, forKey: .showCertifications) ?? true
        self.showEducation = try c.decodeIfPresent(Bool.self, forKey: .showEducation) ?? true
        self.strictOnePage = try c.decodeIfPresent(Bool.self, forKey: .strictOnePage) ?? false
        self.customCss = try c.decodeIfPresent(String.self, forKey: .customCss)
    }
}

public struct GenerationHistoryItem: Codable, Identifiable, Equatable, Sendable {
    public var id: String
    public var timestamp: String
    public var company: String
    public var role: String
    public var documentType: String
    public var resumeData: ResumeData
    public var renderedHtml: String
    public var score: Int
    public var hiringNote: String?

    enum CodingKeys: String, CodingKey {
        case id, timestamp, company, role
        case documentType = "document_type"
        case resumeData = "resume_data"
        case renderedHtml = "rendered_html"
        case score
        case hiringNote = "hiring_note"
    }

    public init(
        id: String = UUID().uuidString,
        timestamp: String,
        company: String,
        role: String,
        documentType: String,
        resumeData: ResumeData,
        renderedHtml: String,
        score: Int,
        hiringNote: String? = nil
    ) {
        self.id = id
        self.timestamp = timestamp
        self.company = company
        self.role = role
        self.documentType = documentType
        self.resumeData = resumeData
        self.renderedHtml = renderedHtml
        self.score = score
        self.hiringNote = hiringNote
    }
}

public enum JobTitleFormatter {
    private static let acronyms: [String: String] = [
        "ui": "UI", "ux": "UX", "ui/ux": "UI/UX", "ai": "AI", "ml": "ML",
        "api": "API", "apis": "APIs", "ci/cd": "CI/CD", "cicd": "CI/CD",
        "qa": "QA", "aws": "AWS", "gcp": "GCP", "devops": "DevOps",
        "ios": "iOS", "rxjs": "RxJS", "it": "IT", "iot": "IoT", "saas": "SaaS"
    ]

    private static let minorWords: Set<String> = [
        "and", "or", "of", "in", "for", "with", "the", "at", "to", "&"
    ]

    public static func format(_ title: String?) -> String {
        guard let title = title?.trimmingCharacters(in: CharacterSet(charactersIn: "—–-|:•,; \t\n")), !title.isEmpty else {
            return "Senior Frontend Engineer"
        }

        let tokens = title.split(separator: " ")
        var result: [String] = []

        for (i, token) in tokens.enumerated() {
            if token == "-" || token == "–" || token == "—" || token == "/" {
                result.append(String(token))
                continue
            }
            let low = token.lowercased()
            if let acr = acronyms[low] {
                result.append(acr)
            } else if token.contains("/") {
                let parts = token.split(separator: "/")
                let formatted = parts.map { acronyms[String($0).lowercased()] ?? String($0).capitalized }
                result.append(formatted.joined(separator: "/"))
            } else if token.contains("-") {
                let parts = token.split(separator: "-")
                let formatted = parts.map { acronyms[String($0).lowercased()] ?? String($0).capitalized }
                result.append(formatted.joined(separator: "-"))
            } else if i > 0 && minorWords.contains(low) {
                result.append(low)
            } else {
                result.append(token.capitalized)
            }
        }

        return result.joined(separator: " ")
    }
}
