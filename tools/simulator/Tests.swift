// Uses the to-do app on the iPhone simulator. tools/simulator/test.py runs it.

import XCTest

@MainActor
final class Tests: XCTestCase {
    private let app = XCUIApplication()
    private var box: XCUIElement { app.webViews.textFields["New task"] }
    private var add: XCUIElement { app.webViews.buttons["Add"] }

    override func setUp() async throws { continueAfterFailure = false }

    private func start() {
        app.terminate()
        app.launch()
        XCTAssert(box.waitForExistence(timeout: 30), "The app did not start")
    }

    private func type(_ text: String) {
        box.tap()
        box.typeText(text)
        add.tap()
    }

    private func task(_ text: String) -> XCUIElement { app.webViews.switches[text] }

    /// Whether the page is light at its left edge, below the clock.
    private func isLight() -> Bool {
        let picture = app.screenshot().image.cgImage!
        var pixel = [UInt8](repeating: 0, count: 4)
        let context = CGContext(
            data: &pixel, width: 1, height: 1, bitsPerComponent: 8, bytesPerRow: 4, space: CGColorSpaceCreateDeviceRGB(),
            bitmapInfo: CGImageAlphaInfo.premultipliedLast.rawValue)!
        context.draw(picture.cropping(to: CGRect(x: 6, y: picture.height / 2, width: 1, height: 1))!, in: CGRect(x: 0, y: 0, width: 1, height: 1))
        return pixel[0] > 128
    }

    private func choose(_ look: String) {
        app.webViews.buttons["Light or dark"].tap()
        // iOS calls a button that can stay pressed a switch.
        app.webViews.switches[look].tap()
        sleep(1)
    }

    func testLook() {
        XCUIDevice.shared.appearance = .dark
        start()
        XCTAssertFalse(isLight(), "The app does not follow a dark device")
        XCUIDevice.shared.appearance = .light
        sleep(2)
        XCTAssert(isLight(), "The app does not follow a light device")
        choose("Dark")
        XCTAssertFalse(isLight(), "The switch does not work")
        start()
        XCTAssertFalse(isLight(), "The switch was not kept")
        choose("Ivory")
        XCUIDevice.shared.appearance = .dark
        start()
        XCTAssert(isLight(), "The switch was not kept")
        choose("Same as the device")
        XCTAssertFalse(isLight(), "The app does not follow the device again")
    }

    func testTasks() {
        start()
        XCTAssertEqual(app.webViews.switches.count, 0, "The first list is not empty")

        add.tap()
        let error = app.webViews.staticTexts["Type a task first."]
        XCTAssert(error.waitForExistence(timeout: 5))
        type("Buy milk")
        type("Read a book")
        XCTAssert(task("Read a book").waitForExistence(timeout: 5))
        XCTAssert(error.exists, "The error went away by itself")
        XCTAssert(app.keyboards.firstMatch.exists, "No keyboard, so it cannot hide the error")
        let picture = XCTAttachment(screenshot: app.screenshot())
        picture.lifetime = .keepAlways
        add(picture)
        XCTAssertLessThan(error.frame.maxY, app.keyboards.firstMatch.frame.minY, "The keyboard hides the error")
        app.webViews.buttons["Dismiss"].tap()
        XCTAssert(error.waitForNonExistence(timeout: 5))

        task("Buy milk").tap()
        // The ticked task is now the last one.
        app.webViews.buttons["Delete"].firstMatch.tap()
        XCTAssert(task("Read a book").waitForNonExistence(timeout: 5))

        start()
        XCTAssert(task("Buy milk").waitForExistence(timeout: 5), "The task was not kept")
        XCTAssertEqual(app.webViews.switches.count, 1)
        XCTAssertEqual(task("Buy milk").value as? String, "1", "The tick was not kept")
    }
}
