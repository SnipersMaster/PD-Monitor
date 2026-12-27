package app.pdmonitor.ui

import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import app.pdmonitor.core.ApiException
import app.pdmonitor.core.shown
import kotlinx.coroutines.launch

@Composable
fun SettingsPage() = PageFrame(T.settings()) {
    val model = LocalModel.current
    val navigator = LocalNavigator.current
    val user = model.user ?: return@PageFrame
    val action = rememberAction()
    var leaving by remember { mutableStateOf<(() -> Unit)?>(null) }
    val unsent = model.outbox.items.value.count { it.owner == user.id }

    Block { Text(user.name, style = MaterialTheme.typography.titleMedium); Hint(user.contact) }
    action.Error()
    if (user.isDoctor) OpenCard(T.myVerification(), T.myVerificationText()) { navigator.open(Screen.Verification) }
    else OpenCard(T.myDetails(), null) { navigator.open(Screen.Details) }
    Choice(T.language(), listOf(false to "English", true to "العربية"), model.arabic) { arabic ->
        model.useLanguage(arabic)
        // Without a connection the server hears it when the app next starts.
        model.scope.launch { try { model.tellLanguage() } catch (_: Exception) { } }
    }
    Tick(T.outside(), user.outsideMessages) { on -> action.run { model.keep(model.api.updateMe(outsideMessages = on)) } }
    OpenCard(T.changePassword(), null) { navigator.open(Screen.Password) }
    fun signOut(everywhere: Boolean) {
        val go = { action.run { model.signOut(everywhere) } }
        if (unsent > 0) leaving = go else go()
    }
    SecondButton(T.signOut(), !action.busy) { signOut(everywhere = false) }
    PlainButton(T.everywhere(), !action.busy) { signOut(everywhere = true) }
    PlainButton(T.closeAccount(), danger = true) { navigator.open(Screen.CloseAccount) }
    Hint(T.version(model.platform.version))
    leaving?.let { go -> Ask(T.signOutAsk(unsent), T.signOut(), close = { leaving = null }, action = go) }
}

@Composable
fun DetailsPage() {
    val model = LocalModel.current
    val navigator = LocalNavigator.current
    val user = model.user ?: return
    PageLoad(T.myDetails(), navigator::back, { listOfNotNull(if (user.isPatient) model.api.profile() else null) }) { loaded ->
        val profile = loaded.firstOrNull()
        val action = rememberAction()
        var name by rememberText(profile?.name ?: user.name)
        var details by rememberDetails(shown("date", profile?.birthDate.orEmpty()), profile?.treatmentType.orEmpty(), profile?.cyclerModel.orEmpty())
        val wrongDate = T.problem("DATE")()
        PageFrame(T.myDetails(), navigator::back) {
            TextBox(T.name(), name, { name = it })
            if (profile != null) {
                DetailsBoxes(details) { details = it }
                Hint(T.detailsHint())
            }
            action.Error()
            BigButton(T.save(), name.isNotBlank(), action.busy) {
                action.run {
                    if (profile != null) {
                        val born = details.birthDateOrNull()
                        if (born == null) {
                            action.error = wrongDate
                            return@run
                        }
                        model.api.updateProfile(profile.copy(name = name.trim(), birthDate = born, treatmentType = details.treatment, cyclerModel = details.cycler.trim()))
                    }
                    model.keep(model.api.updateMe(name = name.trim()))
                    navigator.back()
                }
            }
        }
    }
}

@Composable
fun PasswordPage() {
    val model = LocalModel.current
    val navigator = LocalNavigator.current
    val action = rememberAction()
    var old by remember { mutableStateOf("") }
    var new by remember { mutableStateOf("") }
    PageFrame(T.changePassword(), navigator::back) {
        PasswordBox(T.oldPassword(), old) { old = it }
        PasswordBox(T.newPassword(), new, T.passwordRule()) { new = it }
        Hint(T.changePasswordHint())
        action.Error()
        BigButton(T.save(), old.isNotEmpty() && new.isNotEmpty(), action.busy) {
            action.run {
                model.api.changePassword(old, new)
                // The old session has ended. Signing in at once keeps this phone and its unsent readings.
                try {
                    model.user?.let { model.signIn(it.contact, new) }
                    navigator.back()
                } catch (_: ApiException) {
                    model.sessionEnded() // two-step sign-in needs its code; the sign-in page asks for it
                }
            }
        }
    }
}

@Composable
fun CloseAccountPage() {
    val model = LocalModel.current
    val navigator = LocalNavigator.current
    val action = rememberAction()
    var password by remember { mutableStateOf("") }
    PageFrame(T.closeAccount(), navigator::back) {
        Text(if (model.user?.isDoctor == true) T.closeAccountDoctor() else T.closeAccountText())
        PasswordBox(T.password(), password) { password = it }
        action.Error()
        SecondButton(T.closeAccount(), password.isNotEmpty() && !action.busy, danger = true) {
            action.run {
                model.api.closeAccount(password)
                model.forget()
            }
        }
    }
}
