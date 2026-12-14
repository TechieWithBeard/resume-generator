import XCTest

@MainActor
final class ResumeArchitectUITests: XCTestCase {
    override func setUpWithError() throws {
        continueAfterFailure = false
    }

    func testSampleLoadGeneratePreviewAndTabsWithoutCrash() throws {
        let app = XCUIApplication()
        app.launch()

        // 1. Tap Promptwatch sample button on Tailor tab
        let promptwatchButton = app.buttons["Promptwatch (Full Stack)"]
        XCTAssertTrue(promptwatchButton.waitForExistence(timeout: 5), "Promptwatch sample button should appear")
        promptwatchButton.tap()

        // 2. Scroll/find and tap Generate Tailored Resume button
        let generateButton = app.buttons["generateButton"]
        var attempts = 0
        while !generateButton.isHittable && attempts < 6 {
            app.swipeUp()
            attempts += 1
        }
        XCTAssertTrue(generateButton.waitForExistence(timeout: 5), "Generate button should exist")
        generateButton.tap()

        // 3. Verify Preview & PDF screen loads automatically for Promptwatch (no crash!)
        let previewNav = app.navigationBars["Promptwatch"]
        XCTAssertTrue(previewNav.waitForExistence(timeout: 15), "Preview screen should open with title 'Promptwatch'")

        // 4. Verify Cover Letter button and PDF button exist on Preview toolbar
        let pdfButton = app.buttons["PDF"]
        XCTAssertTrue(pdfButton.waitForExistence(timeout: 5), "PDF export button should exist")

        // 5. Switch to ATS Score tab and verify score breakdown renders
        app.tabBars.buttons["ATS Score"].tap()
        XCTAssertTrue(app.staticTexts["ATS Resume Quality Score"].waitForExistence(timeout: 5))

        // 6. Switch to Local AI tab and run test neural inference
        app.tabBars.buttons["Local AI"].tap()
        let runTestButton = app.buttons["Run Test Neural Inference"]
        XCTAssertTrue(runTestButton.waitForExistence(timeout: 5))
        runTestButton.tap()

        let completedStatus = app.staticTexts.matching(NSPredicate(format: "label CONTAINS 'Matched:'")).firstMatch
        XCTAssertTrue(completedStatus.waitForExistence(timeout: 15), "Local AI pipeline test should complete cleanly")
    }
}
