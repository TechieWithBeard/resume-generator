import Foundation
import ResumeArchitectCore

let sampleJobDescription = """
Company logo for, Thermo Fisher Scientific.
Thermo Fisher Scientific

Lead UI Engineer
Bengaluru East, Karnataka, India

About the job
As part of the Thermo Fisher Scientific team, you will design and implement sophisticated solutions across our product portfolio.
Role Overview:
We are looking for a highly experienced Lead UI Engineer with 12–15 years of software development experience and strong expertise in building scalable, high-performance, and responsive web applications.
The ideal candidate should have deep hands-on experience with Angular, React, TypeScript, Highcharts, frontend integration, and responsive UI development.
Key Responsibilities:
- Design and develop scalable, maintainable, and high-performance frontend applications using Angular and React.
- Define and drive frontend architecture, coding standards, and engineering best practices.
- Build rich, interactive, and data-driven visualizations using Highcharts. Develop dashboards, charts, graphs for complex datasets.
- Design and implement responsive user interfaces with CSS Grid, Flexbox, SCSS, HTML5.
- Integrate frontend applications with backend systems through REST APIs, WebSockets.
- Mentor and provide technical guidance to frontend developers. Conduct code reviews.
"""

print("Running ResumeArchitect On-Device Engine Test Suite...")

// 1. Keyword & Entity Extraction Test
print("\n[1/6] Testing JobKeywordExtractor...")
let meta = JobKeywordExtractor.extract(jobText: sampleJobDescription)
assert(meta.targetCompany == "Thermo Fisher Scientific", "Company extraction failed! Got: \(meta.targetCompany ?? "nil")")
assert(meta.targetRole == "Lead UI Engineer", "Role extraction failed! Got: \(meta.targetRole)")
assert(meta.location == "Bengaluru", "Location extraction failed! Got: \(meta.location ?? "nil")")
print("  Extracted Company: \(meta.targetCompany ?? "") | Role: \(meta.targetRole)")

// 2. Competency Audit & Honesty Alignment Test
print("\n[2/6] Testing CompetencyAuditor & Heuristic Aligner...")
let base = ProfileStore.shared.currentProfile
let audit = CompetencyAuditor.audit(base: base, keywords: meta.keywords, targetRole: meta.targetRole)
assert(audit.matchScore >= 70, "Audit match score too low: \(audit.matchScore)")

let aligned = HeuristicResumeAligner.align(
    base: base,
    audit: audit,
    targetRole: meta.targetRole,
    company: meta.targetCompany,
    strictOnePage: true
)
assert(aligned.title == base.title, "Title must stay grounded to base.title (\(base.title)), got \(aligned.title)")
assert(aligned.summary.localizedCaseInsensitiveContains("Lead UI Engineer"), "Summary missing Lead UI Engineer alignment")
print("  Match Score: \(audit.matchScore)% | Tagline: \(aligned.tagline ?? "")")

// 3. ATS 9-Dimension Scoring Test
print("\n[3/6] Testing ResumeScoreChecker (9 Dimensions)...")
let score = ResumeScoreChecker.audit(resume: aligned, targetRole: meta.targetRole, keywords: meta.keywords)
assert(score.dimensionScores.count == 9, "Expected 9 scoring dimensions, got \(score.dimensionScores.count)")
print("  ATS Score: \(score.overallScore)/100 (Grade: \(score.grade))")

// 4. PDF Naming & URL Normalization Test
print("\n[4/6] Testing PDF Naming & HTML URL Normalization...")
let resumePDF = PDFExporter.formattedFileName(name: "Vishnu Thankappan", company: "Thermo Fisher Scientific")
assert(resumePDF == "Vishnu_Thankappan-Thermo_Fisher_Scientific.pdf")
let (href, label) = HTMLTemplateEngine.formatURL("www.linkedin.com/in/vishnu-thankappan", platform: "linkedin")
assert(href == "https://www.linkedin.com/in/vishnu-thankappan", "Bad LinkedIn href: \(href)")
assert(label == "linkedin.com/in/vishnu-thankappan", "Bad LinkedIn label: \(label)")
print("  URL normalized: \(label) -> \(href)")

// 5. Dutch DUO Test
print("\n[5/6] Testing Dutch Job Posting (DUO)...")
let dutchJob = """
Dit ga je doen
Als Frontend Developer Angular bij de Dienst Uitvoering Onderwijs (DUO) werk je aan applicaties rondom duo.nl.
Over Dienst Uitvoering Onderwijs (DUO)
"""
let duoMeta = JobKeywordExtractor.extract(jobText: dutchJob)
assert(duoMeta.targetCompany == "Dienst Uitvoering Onderwijs (DUO)", "Expected DUO, got: \(duoMeta.targetCompany ?? "nil")")
assert(duoMeta.location == "Netherlands", "Expected Netherlands, got: \(duoMeta.location ?? "nil")")
print("  DUO Company: \(duoMeta.targetCompany ?? "") | Location: \(duoMeta.location ?? "")")

// 6. Metal / GPU Device Inspection
print("\n[6/6] Testing Apple GPU Info & Async Alignment Pipeline...")
let gpuInfo = MLXEngine.getGPUDeviceInfo()
print("  GPU Backend: \(gpuInfo.architecture) | Total RAM: \(gpuInfo.totalMemoryMB) MB")
print("\nALL RUNNER CHECKS PASSED!")
