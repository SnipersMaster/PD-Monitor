import Screens
import SwiftUI

private let trialServer = "https://pd-monitor-trial-nlh72.ondigitalocean.app"

/// The pages are in the shared Kotlin code (mobile/screens). This only connects them to iOS.
@main
struct PatientApp: App {
    @Environment(\.scenePhase) private var phase
    private let app: IosApp

    init() {
        // PD_APP_SERVER fixes the server. Without it this is a test version that may use any server.
        let server = Bundle.main.object(forInfoDictionaryKey: "PDServer") as? String ?? ""
        app = IosApp(server: server.isEmpty ? trialServer : server, serverCanChange: server.isEmpty)
    }

    var body: some Scene {
        WindowGroup {
            Pages(app: app)
                .ignoresSafeArea()
                .overlay {
                    // iOS keeps a picture of the app for the list of open apps. It must not show any readings.
                    if phase != .active { Color(red: 0.122, green: 0.306, blue: 0.475).ignoresSafeArea() }
                }
        }
        .onChange(of: phase) { now in
            if now == .background && app.hasWaiting { finishSending() }
        }
    }

    private func finishSending() {
        var task = UIBackgroundTaskIdentifier.invalid
        let end = {
            guard task != .invalid else { return }
            UIApplication.shared.endBackgroundTask(task)
            task = .invalid
        }
        task = UIApplication.shared.beginBackgroundTask(expirationHandler: end)
        app.finishSending(done: end)
    }
}

private struct Pages: UIViewControllerRepresentable {
    let app: IosApp

    func makeUIViewController(context: Context) -> UIViewController { app.page() }
    func updateUIViewController(_ page: UIViewController, context: Context) {}
}
