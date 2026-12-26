package app.pdmonitor.ui

import androidx.compose.ui.window.ComposeUIViewController
import kotlinx.coroutines.launch
import platform.UIKit.UIViewController

/** What the Swift part of the iPhone app uses. */
class IosApp(server: String, serverCanChange: Boolean) {
    private val model = AppModel(IosPlatform(server, serverCanChange))

    fun page(): UIViewController = ComposeUIViewController { App(model) }

    val hasWaiting get() = model.signedIn.value && model.waiting

    /** Uses the short time that iOS gives an app that was just left. */
    fun finishSending(done: () -> Unit) {
        model.scope.launch {
            try { model.sendWaiting() } catch (_: Exception) { } finally { done() }
        }
    }
}
