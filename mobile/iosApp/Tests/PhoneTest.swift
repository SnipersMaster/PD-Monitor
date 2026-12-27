import XCTest

/// Uses the installed app in a simulator, as a person would. Needs a server filled by `manage.py demo` at the
/// address the app was built for, and a sample photo in the simulator's library. See mobile/README.md.
final class PhoneTest: XCTestCase {
    private let app = XCUIApplication()

    override func setUp() {
        continueAfterFailure = false
        app.launchArguments = ["-AppleLanguages", "(en)"]
        app.launch()
    }

    override func tearDown() {
        if (testRun?.failureCount ?? 0) > 0 {
            picture("missing")
            print(app.debugDescription)
        }
    }

    private func find(_ text: String, file: StaticString = #filePath, line: UInt = #line) -> XCUIElement {
        let found = app.descendants(matching: .any).matching(NSPredicate(format: "label CONTAINS %@ OR value CONTAINS %@", text, text))
        XCTAssert(found.firstMatch.waitForExistence(timeout: 40), "\(text) is not on the screen", file: file, line: line)
        return found.element(boundBy: found.count - 1) // the innermost one
    }

    private func tap(_ text: String, file: StaticString = #filePath, line: UInt = #line) {
        let element = find(text, file: file, line: line)
        for _ in 0..<8 where !element.isHittable || element.frame.maxY > app.frame.maxY - 100 { app.swipeUp(velocity: .slow) }
        element.coordinate(withNormalizedOffset: CGVector(dx: 0.5, dy: 0.5)).tap()
    }

    private func type(_ label: String, _ text: String) {
        tap(label)
        app.typeText(text + "\n") // return closes the keyboard
    }

    private func picture(_ name: String) {
        let shot = XCTAttachment(screenshot: XCUIScreen.main.screenshot())
        shot.name = "iphone-\(name)"
        shot.lifetime = .keepAlways
        add(shot)
    }

    func testAPhotoIsReadAndTypedReadingsAreSent() {
        type("Email or mobile number", "patient1@example.com")
        type("Password", "try the platform")
        tap("Sign in")
        _ = find("Send new readings")
        picture("home")

        // iPhones keep photos as HEIC, which the server does not read. The app has to turn it into JPEG.
        tap("Your exchanges of one day")
        tap("Choose from my photos")
        let photos = app.images.matching(NSPredicate(format: "label BEGINSWITH 'Photo'"))
        XCTAssert(photos.firstMatch.waitForExistence(timeout: 40))
        // The newest photo comes first: the sample. The simulator brings older ones of its own.
        photos.firstMatch.coordinate(withNormalizedOffset: CGVector(dx: 0.5, dy: 0.5)).tap()
        app.buttons.matching(NSPredicate(format: "label IN {'Add', 'Done'}")).firstMatch.tap()
        _ = find("Send photos")
        picture("photo")
        tap("Send photos")
        _ = find("Compare every value")
        picture("check")

        // The session comes back from the key chain.
        app.terminate()
        app.launch()
        _ = find("Send new readings")

        tap("From your home devices")
        tap("Type the values")
        type("Systolic", "128")
        type("Diastolic", "81")
        picture("typing")
        tap("These values are right. Send.")
        _ = find("Your readings were sent")
        picture("sent")
        tap("Done")

        // The same app for a doctor, who finds these readings.
        tap("Settings")
        tap("Sign out")
        type("Email or mobile number", "doctor@example.com")
        type("Password", "try the platform")
        tap("Sign in")
        _ = find("To review (")
        picture("doctor-home")
        tap("My patients")
        tap("Example Patient One")
        tap("Trends")
        _ = find("Fluid removed each day")
        picture("doctor-trends")
        tap("Back")
        _ = find("Birth date")
        tap("Back")
        tap("Home")
        tap("Example Patient Two")
        tap("Mark as reviewed")
        _ = find("Marked as reviewed")
        picture("doctor-reviewed")
    }
}
