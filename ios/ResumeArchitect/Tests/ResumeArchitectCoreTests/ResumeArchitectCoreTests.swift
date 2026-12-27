import XCTest
@testable import ResumeArchitectCore

@MainActor
final class ResumeArchitectCoreTests: XCTestCase {

    func testPromptwatchAndJioHotstarExtractionAndTitleHonesty() {
        let base = ProfileStore.shared.currentProfile

        let promptwatchJD = """
        About the job
        As our Senior Full-Stack Developer, you'll own features from start to finish.
        About us & our engineering stackPromptwatch is building the leading platform for Generative Engine Optimization (GEO).
        The stack is a TypeScript monorepo (React, Next.js, Fastify, Prisma, tRPC) on Postgres.
        HQ at Leidseplein, in the heart of Amsterdam.
        """
        let pwMeta = JobKeywordExtractor.extract(jobText: promptwatchJD)
        XCTAssertEqual(pwMeta.targetCompany, "Promptwatch")
        XCTAssertEqual(pwMeta.location, "Amsterdam")

        let pwAudit = CompetencyAuditor.audit(base: base, keywords: pwMeta.keywords, targetRole: pwMeta.targetRole)
        let pwAligned = HeuristicResumeAligner.align(
            base: base,
            audit: pwAudit,
            targetRole: pwMeta.targetRole,
            company: pwMeta.targetCompany,
            strictOnePage: true
        )
        // Must never promote candidate title or hallucinate Leidseplein
        XCTAssertEqual(pwAligned.title, base.title)
        XCTAssertFalse(pwAligned.summary.contains("Leidseplein"))
        XCTAssertTrue(pwAligned.summary.contains("Promptwatch"))

        let jioJD = """
        Job Summary: As a Staff Software Development Engineer, you will demonstrate strong independence.
        About the team: At JioHotstar, the Viewer Experience (VX) org delivers seamless streaming.
        Skills: Strong experience in JavaScript language, especially React.
        """
        let jioMeta = JobKeywordExtractor.extract(jobText: jioJD)
        XCTAssertEqual(jioMeta.targetCompany, "JioHotstar")
        let jioAudit = CompetencyAuditor.audit(base: base, keywords: jioMeta.keywords, targetRole: jioMeta.targetRole)
        let jioAligned = HeuristicResumeAligner.align(base: base, audit: jioAudit, targetRole: jioMeta.targetRole, company: jioMeta.targetCompany)
        XCTAssertEqual(jioAligned.title, base.title)
        XCTAssertFalse(jioAligned.summary.hasPrefix("Accomplished Staff"))
    }

    func testCompactBulletTextNeverLeavesBrokenFragments() {
        let b1 = "Took full ownership of a large Nx monorepo supporting 5+ Angular applications — restructuring CI/CD build pipelines and automation environments to cut build and test times by 25–35%, enabling faster delivery across multiple teams."
        let out1 = HeuristicResumeAligner.compactBulletText(b1, maxChars: 180)
        XCTAssertFalse(out1.hasSuffix("by."))
        XCTAssertTrue(out1.contains("25–35%"))

        let b2 = "Established a frontend testing strategy (unit, integration, e2e) using Karma, Cypress, and Playwright, increasing regression confidence and supporting more frequent, stable releases."
        let out2 = HeuristicResumeAligner.compactBulletText(b2, maxChars: 180)
        XCTAssertLessThanOrEqual(out2.count, 180)
        XCTAssertFalse(out2.hasSuffix("stable."))
    }

    func testURLNormalizationAndIconOutsideAnchor() {
        let (href, label) = HTMLTemplateEngine.formatURL("www.linkedin.com/in/vishnu-thankappan", platform: "linkedin")
        XCTAssertEqual(href, "https://www.linkedin.com/in/vishnu-thankappan")
        XCTAssertEqual(label, "linkedin.com/in/vishnu-thankappan")

        let (hrefDup, labelDup) = HTMLTemplateEngine.formatURL("linkedin.com/in/www.linkedin.com/in/vishnu-thankappan", platform: "linkedin")
        XCTAssertEqual(hrefDup, "https://www.linkedin.com/in/vishnu-thankappan")
        XCTAssertEqual(labelDup, "linkedin.com/in/vishnu-thankappan")

        let base = ProfileStore.shared.currentProfile
        let html = HTMLTemplateEngine.render(
            resume: base,
            templateId: "executive",
            config: TemplateConfig(templateId: "executive", strictOnePage: true)
        )
        XCTAssertTrue(html.contains("<span class=\"contact-icon\">🔗 </span><a href=\"https://www.linkedin.com/in/vishnu-thankappan\""))
        XCTAssertTrue(html.contains("Frontend Architecture:"))
        XCTAssertFalse(html.contains("Frontendarchitecture:"))
    }

    func testGGUFValidationRejectsCorruptedOrHTMLFiles() throws {
        let tmpDir = FileManager.default.temporaryDirectory.appendingPathComponent(UUID().uuidString)
        try FileManager.default.createDirectory(at: tmpDir, withIntermediateDirectories: true)
        defer { try? FileManager.default.removeItem(at: tmpDir) }

        let badFile = tmpDir.appendingPathComponent("broken.gguf")
        try "<html>404 Not Found</html>".data(using: .utf8)?.write(to: badFile)

        XCTAssertThrowsError(try LlamaContext.validateGGUFFile(atPath: badFile.path)) { error in
            guard case LlamaError.invalidModelFile = error else {
                XCTFail("Expected invalidModelFile error, got \(error)")
                return
            }
        }
    }

    func testAlignmentPipelineCompletesOffMainThreadWithoutCrashing() async {
        let base = ProfileStore.shared.currentProfile
        let (aligned, audit, note, milestones) = await LocalSLMInference.runAlignmentPipeline(
            base: base,
            targetRole: "Senior Frontend Engineer",
            company: "Promptwatch",
            keywords: ["TypeScript", "React", "Playwright", "Angular"],
            documentType: "resume",
            strictOnePage: true
        )
        XCTAssertEqual(aligned.title, base.title)
        XCTAssertFalse(note.isEmpty)
        XCTAssertGreaterThanOrEqual(audit.matchScore, 60)
        XCTAssertGreaterThanOrEqual(milestones.count, 3)
    }

    func testMyntraTechnicalLeadFrontendExtractionAndJammedSkills() {
        let myntraJD = """
        Technical Lead- FronetendJob ID 6187376008Bangalore, Karnataka, India6Y - 9YPosted 4 days ago ApplyAbout the CompanySimilar JobsWho are we?Myntra is India's leading fashion and lifestyle platform.
        Own the test strategy across layers (unit, contract, end to end). Mentor junior engineers.
        Deep understanding of responsive design, state management, and accessibility.
        Required Skills reacta ngular oops UI J avascript Typescript
        """
        let meta = JobKeywordExtractor.extract(jobText: myntraJD)
        XCTAssertEqual(meta.targetCompany, "Myntra")
        XCTAssertEqual(meta.targetRole, "Technical Lead - Frontend")
        let kwsLow = Set(meta.keywords.map { $0.lowercased() })
        for expected in ["react", "angular", "oop", "javascript", "typescript", "responsive design", "unit testing", "e2e testing", "mentoring"] {
            XCTAssertTrue(kwsLow.contains(expected), "Missing \(expected) in \(kwsLow)")
        }
    }

    func testMyntraAlignmentRetainsVerifiedReactBulletsUnderOnePage() async {
        var base = ProfileStore.shared.currentProfile
        if !base.experience.isEmpty {
            base.experience[0].highlights.append(
                "Designed scalable React frontend architectures using functional components, React Hooks, and TypeScript, emphasizing component reusability and maintainability."
            )
        }
        let (aligned, _, _, _) = await LocalSLMInference.runAlignmentPipeline(
            base: base,
            targetRole: "Technical Lead - Frontend",
            company: "Myntra",
            keywords: ["React", "Angular", "TypeScript", "JavaScript", "Playwright", "Unit Testing"],
            documentType: "resume",
            strictOnePage: true
        )
        let role0Highlights = aligned.experience.first?.highlights ?? []
        XCTAssertTrue(role0Highlights.contains(where: { $0.lowercased().contains("react") }), "Expected React bullet in role0 highlights: \(role0Highlights)")
        XCTAssertTrue((aligned.tagline ?? "").contains("React"))
    }
}
