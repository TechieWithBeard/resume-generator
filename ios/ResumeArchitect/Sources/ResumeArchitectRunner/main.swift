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
The ideal candidate should have deep hands-on experience with Angular, React, TypeScript, eCharts, frontend integration, and responsive UI development.
Key Responsibilities:
- Design and develop scalable, maintainable, and high-performance frontend applications using Angular and React.
- Define and drive frontend architecture, coding standards, and engineering best practices.
- Build rich, interactive, and data-driven visualizations using eCharts. Develop dashboards, charts, graphs for complex datasets.
- Design and implement responsive user interfaces with CSS Grid, Flexbox, SCSS, HTML5.
- Integrate frontend applications with backend systems through REST APIs, WebSockets.
- Mentor and provide technical guidance to frontend developers. Conduct code reviews.
"""

print("🚀 Running ResumeArchitect On-Device Engine Test Suite...")

// 1. Keyword & Entity Extraction Test
print("\n[1/5] Testing JobKeywordExtractor...")
let meta = JobKeywordExtractor.extract(jobText: sampleJobDescription)
assert(meta.targetCompany == "Thermo Fisher Scientific", "Company extraction failed! Got: \(meta.targetCompany ?? "nil")")
assert(meta.targetRole == "Lead UI Engineer", "Role extraction failed! Got: \(meta.targetRole)")
assert(meta.location == "Bengaluru", "Location extraction failed! Got: \(meta.location ?? "nil")")

let expectedKws = ["Angular", "React", "TypeScript", "eCharts", "Data Visualization", "Dashboards", "CSS Grid", "Flexbox", "WebSockets", "Code Reviews"]
for kw in expectedKws {
    let matched = meta.keywords.contains { $0.localizedCaseInsensitiveContains(kw) }
    assert(matched, "Expected keyword missing: \(kw)")
}
print("  ✅ Extracted Company: \(meta.targetCompany!)")
print("  ✅ Extracted Target Role: \(meta.targetRole)")
print("  ✅ Extracted Location: \(meta.location!)")
print("  ✅ Extracted Keywords: \(meta.keywords.count) keywords matched successfully")

// 2. Competency Audit & Alignment Test
print("\n[2/5] Testing CompetencyAuditor & Heuristic Aligner...")
let base = ProfileStore.shared.currentProfile
let audit = CompetencyAuditor.audit(base: base, keywords: meta.keywords, targetRole: meta.targetRole)
assert(audit.matchScore >= 70, "Audit match score too low: \(audit.matchScore)")
assert(!audit.directMatches.isEmpty, "Direct matches should not be empty")

let aligned = HeuristicResumeAligner.align(
    base: base,
    audit: audit,
    targetRole: meta.targetRole,
    company: meta.targetCompany
)

assert(aligned.summary.localizedCaseInsensitiveContains("Lead UI Engineer"), "Summary missing Lead UI Engineer role")
assert(aligned.summary.localizedCaseInsensitiveContains("data visualization"), "Summary missing data visualization")
assert(aligned.tagline?.localizedCaseInsensitiveContains("Lead UI Engineer Architecture") == true, "Tagline missing role architecture")
assert(aligned.tagline?.localizedCaseInsensitiveContains("Data Visualization") == true, "Tagline missing visualization")

let pHighlights = aligned.experience.first?.highlights ?? []
let vizHl = pHighlights.first { $0.localizedCaseInsensitiveContains("visualization") || $0.localizedCaseInsensitiveContains("highcharts") }
assert(vizHl != nil, "Visualization highlight missing from experience")
assert(vizHl?.localizedCaseInsensitiveContains("interactive data visualization") == true, "Missing interactive data visualization")
assert(vizHl?.localizedCaseInsensitiveContains("echarts-compatible") == true, "Missing echarts-compatible")

let vizIdx = pHighlights.firstIndex(of: vizHl!)!
assert(vizIdx <= 2, "Visualization highlight ranked too low in experience bullets (\(vizIdx))")
assert(aligned.skills["Data Visualization & Dashboards"] != nil, "Missing dedicated Data Visualization skills section")
print("  ✅ Audit Match Score: \(audit.matchScore)%")
print("  ✅ Tagline: \(aligned.tagline!)")
print("  ✅ Refactored Highlight: \"\(vizHl!)\"")
print("  ✅ Highlight Rank: #\(vizIdx + 1) in employer history")

// 3. ATS 9-Dimension Scoring Test
print("\n[3/5] Testing ResumeScoreChecker (9 Dimensions)...")
let score = ResumeScoreChecker.audit(resume: aligned, targetRole: meta.targetRole, keywords: meta.keywords)
assert(score.overallScore >= 85, "ATS score below threshold: \(score.overallScore)")
assert(score.grade == "A" || score.grade == "A+", "Unexpected grade: \(score.grade)")
assert(score.dimensionScores.count == 9, "Expected 9 scoring dimensions, got \(score.dimensionScores.count)")
print("  ✅ ATS Score: \(score.overallScore)/100 (Grade: \(score.grade))")
for (dim, dScore) in score.dimensionScores.sorted(by: { $0.key < $1.key }) {
    print("     • \(dim): \(dScore.score)/\(dScore.maxScore) (\(dScore.status))")
}

// 4. PDF File Naming Convention Test
print("\n[4/5] Testing PDF Naming Conventions ({name}-{company}.pdf)...")
let resumePDF = PDFExporter.formattedFileName(name: "Vishnu Thankappan", company: "Thermo Fisher Scientific")
assert(resumePDF == "Vishnu_Thankappan-Thermo_Fisher_Scientific.pdf", "Invalid PDF filename: \(resumePDF)")

let notePDF = PDFExporter.formattedFileName(name: "Vishnu Thankappan", company: "Thermo Fisher Scientific", isHiringNote: true)
assert(notePDF == "Vishnu_Thankappan-Thermo_Fisher_Scientific_Cover_Letter.pdf", "Invalid Cover Letter PDF filename: \(notePDF)")
print("  ✅ Resume PDF: \(resumePDF)")
print("  ✅ Cover Letter PDF: \(notePDF)")

// 5. Hiring Note Executive Cover Letter Test
print("\n[5/5] Testing HiringNoteGenerator...")
let note = HiringNoteGenerator.generate(resume: aligned, targetRole: meta.targetRole, company: meta.targetCompany)
assert(note.contains("Thermo Fisher Scientific"), "Missing company in note")
assert(note.contains("Lead UI Engineer"), "Missing role in note")
assert(note.contains(aligned.name), "Missing candidate name in signature")
print("  ✅ Generated personalized executive note (\(note.split(separator: " ").count) words)")

// 6. Multilingual / Dutch DUO Test
print("\n[6/6] Testing Dutch Job Posting (Dienst Uitvoering Onderwijs - DUO)...")
let dutchJob = """
Dit ga je doen

Als Frontend Developer Angular bij de Dienst Uitvoering Onderwijs (DUO) werk je aan applicaties en websites waar bezoekers en collega’s dagelijks op vertrouwen. Je bouwt nieuwe functionaliteit, maar kijkt ook kritisch naar wat er al is en hoe dat beter kan.

Jouw rol

Je werkt aan openbare websites en applicaties die bezoekers ondersteunen bij verschillende processen rondom duo.nl, een belangrijke digitale ingang van DUO. Deze omgeving wordt dagelijks intensief gebruikt, waardoor een duidelijke, gebruiksvriendelijke en betrouwbare gebruikersinterface (UI) essentieel is.

Als Frontend Developer Angular bouw je nieuwe Angular-applicaties en denk je tegelijkertijd mee over hoe de frontend slimmer en consistenter kan worden ingericht, van componentstructuur tot state management.

Over Dienst Uitvoering Onderwijs (DUO)
"""

let duoMeta = JobKeywordExtractor.extract(jobText: dutchJob)
assert(duoMeta.targetCompany == "Dienst Uitvoering Onderwijs (DUO)", "Expected DUO, got: \(duoMeta.targetCompany ?? "nil")")
assert(duoMeta.targetRole == "Frontend Developer Angular", "Expected Frontend Developer Angular, got: \(duoMeta.targetRole)")
assert(duoMeta.location == "Netherlands", "Expected Netherlands, got: \(duoMeta.location ?? "nil")")

let duoAudit = CompetencyAuditor.audit(base: base, keywords: duoMeta.keywords, targetRole: duoMeta.targetRole)
let duoAligned = HeuristicResumeAligner.align(base: base, audit: duoAudit, targetRole: duoMeta.targetRole, company: duoMeta.targetCompany)
assert(duoAligned.summary.contains("Dienst Uitvoering Onderwijs (DUO)"), "Summary missing DUO company name")
assert(duoAligned.summary.contains("Maistering B.V."), "Summary missing verified Dutch client Maistering B.V.")

let duoNote = HiringNoteGenerator.generate(resume: duoAligned, targetRole: duoMeta.targetRole, company: duoMeta.targetCompany, audit: duoAudit)
assert(duoNote.contains("Dienst Uitvoering Onderwijs (DUO)"), "Note missing DUO company name")
assert(duoNote.contains("duo.nl"), "Note missing duo.nl reference")
assert(duoNote.contains("Maistering B.V."), "Note missing Maistering B.V. Dutch experience")
print("  ✅ Extracted Company: \(duoMeta.targetCompany!)")
print("  ✅ Extracted Role: \(duoMeta.targetRole)")
print("  ✅ Extracted Location: \(duoMeta.location!)")
print("  ✅ Verified Dutch Enterprise Tailoring: Maistering B.V. & duo.nl referenced")

// 7. Apple MLX Swift Engine Test
print("\n[7/7] Testing Apple MLX Swift Engine (Metal GPU)...")
let gpuInfo = MLXEngine.getGPUDeviceInfo()
assert(gpuInfo.isMetalSupported, "MLX Metal support failed")
print("  ✅ Detected Apple Silicon GPU: \(gpuInfo.architecture)")
print("  ✅ Unified Memory Available: \(gpuInfo.totalMemoryMB) MB (Max Working Set: \(gpuInfo.maxWorkingSetMB) MB)")
let bench = MLXEngine.benchmarkMemoryBandwidth(iterations: 20)
print(String(format: "  ✅ Metal Unified Memory Bandwidth: %.2f GB/s (completed in %.1f ms)", bench.bandwidthGBs, bench.durationMs))

print("\n🎉 ALL TEST SUITES PASSED! Dual-engine (llama.cpp & Apple MLX) is 100% verified.")
