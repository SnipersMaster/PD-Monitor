package app.pdmonitor.ui

import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.ui.text.input.KeyboardType
import app.pdmonitor.core.ApiException
import app.pdmonitor.core.MistakeException
import app.pdmonitor.core.PatientDetails
import app.pdmonitor.core.Registration
import app.pdmonitor.core.normalise
import app.pdmonitor.core.isServerAddress
import app.pdmonitor.core.western

private enum class Step { SIGN_IN, OTP, WEB, REGISTER, VERIFY, FORGOT, RESET }

@Composable
fun SignedOut() {
    val model = LocalModel.current
    var step by rememberSaveable { mutableStateOf(Step.SIGN_IN) }
    var contact by rememberText(model.user?.contact.orEmpty())
    var password by remember { mutableStateOf("") } // never written down
    var code by rememberText()
    var changed by rememberSaveable { mutableStateOf(false) }
    val action = rememberAction()
    fun go(next: Step) {
        action.error = null
        code = ""
        step = next
    }

    when (step) {
        Step.SIGN_IN, Step.OTP -> PageFrame(T.appName(), if (step == Step.OTP) ({ go(Step.SIGN_IN) }) else null, actions = { LanguageButton() }) {
            Notice(T.trial(), Warn, WarnPale)
            Text(T.signIn(), style = MaterialTheme.typography.headlineMedium)
            if (model.user != null) Hint(T.signInAgain())
            if (changed) Notice(T.passwordChanged(), Good, GoodPale)
            if (step == Step.OTP) {
                TextBox(T.otp(), code, { code = it }, keyboard = KeyboardType.Number, latin = true)
            } else {
                ContactBox(contact) { contact = it }
                PasswordBox(T.password(), password) { password = it }
            }
            action.Error()
            BigButton(T.signIn(), contact.isNotBlank() && password.isNotEmpty(), action.busy) {
                action.run {
                    try {
                        model.signIn(contact, password, western(code))
                    } catch (error: ApiException) {
                        when (error.code) {
                            "otp_required" -> go(Step.OTP)
                            "contact_not_verified" -> go(Step.VERIFY)
                            "use_web" -> { password = ""; go(Step.WEB) }
                            else -> throw error
                        }
                    }
                }
            }
            if (step == Step.SIGN_IN) {
                PlainButton(T.forgot()) { go(Step.FORGOT) }
                SecondButton(T.newHere()) { go(Step.REGISTER) }
                if (model.platform.serverCanChange) ServerBox()
            }
        }

        Step.WEB -> PageFrame(T.adminTitle(), { go(Step.SIGN_IN) }) { WebCard(T.adminsUseWeb(), "sign-in") }

        Step.REGISTER -> RegisterPage(contact, { go(Step.SIGN_IN) }) { usedContact, usedPassword ->
            contact = usedContact
            password = usedPassword
            go(Step.VERIFY)
        }

        Step.VERIFY -> PageFrame(T.confirm(), { go(Step.SIGN_IN) }) {
            Text(T.codeSent(contact))
            TextBox(T.code(), code, { code = it }, keyboard = KeyboardType.Number, latin = true)
            // Gone after Android stopped the app in between; the code alone is not enough.
            if (password.isEmpty()) PasswordAgain { password = it }
            action.Error()
            BigButton(T.confirm(), code.isNotBlank() && password.isNotEmpty(), action.busy) { action.run { model.verify(contact, password, western(code)) } }
            PlainButton(T.resend(), !action.busy) { action.run { model.api.resendCode(contact) } }
        }

        Step.FORGOT -> PageFrame(T.forgot(), { go(Step.SIGN_IN) }) {
            ContactBox(contact) { contact = it }
            action.Error()
            BigButton(T.sendCode(), contact.isNotBlank(), action.busy) {
                action.run {
                    model.api.requestReset(contact)
                    password = ""
                    go(Step.RESET)
                }
            }
        }

        Step.RESET -> PageFrame(T.newPassword(), { go(Step.FORGOT) }) {
            Text(T.codeSent(contact))
            TextBox(T.code(), code, { code = it }, keyboard = KeyboardType.Number, latin = true)
            PasswordBox(T.newPassword(), password, T.passwordRule()) { password = it }
            action.Error()
            BigButton(T.save(), code.isNotBlank() && password.isNotEmpty(), action.busy) {
                action.run {
                    model.api.reset(contact, western(code), password)
                    password = ""
                    changed = true
                    go(Step.SIGN_IN)
                }
            }
        }
    }
}

@Composable
private fun PasswordAgain(done: (String) -> Unit) {
    var typed by remember { mutableStateOf("") }
    PasswordBox(T.password(), typed) { typed = it }
    SecondButton(T.save(), typed.isNotEmpty()) { done(typed) }
}

@Composable
private fun RegisterPage(startContact: String, back: () -> Unit, registered: (String, String) -> Unit) {
    val model = LocalModel.current
    val action = rememberAction()
    var role by rememberText("patient")
    var name by rememberText()
    var contact by rememberText(startContact)
    var password by remember { mutableStateOf("") }
    var details by rememberDetails("", "", "")
    var profession by rememberProfession()
    var outside by rememberSaveable { mutableStateOf(false) }
    val wrongDate = T.problem("DATE")()

    PageFrame(T.register(), back, actions = { LanguageButton() }) {
        Choice(T.iAm(), listOf("patient" to T.patient(), "caregiver" to T.caregiver(), "doctor" to T.aDoctor()), role) { role = it }
        if (role == "doctor") {
            Hint(T.doctorRegisters())
            ProfessionBoxes(profession) { profession = it }
        } else TextBox(T.name(), name, { name = it })
        ContactBox(contact) { contact = it }
        PasswordBox(T.password(), password, T.passwordRule()) { password = it }
        if (role == "patient") DetailsBoxes(details) { details = it }
        Tick(T.outside(), outside) { outside = it }
        action.Error()
        val complete = when (role) {
            "patient" -> name.isNotBlank() && details.complete
            "doctor" -> profession.complete
            else -> name.isNotBlank()
        }
        BigButton(T.register(), complete && contact.isNotBlank() && password.isNotEmpty(), action.busy) {
            action.run {
                val born = details.birthDateOrNull()
                if (role == "patient" && born == null) {
                    action.error = wrongDate
                    return@run
                }
                model.api.register(
                    Registration(
                        role, contact, password, (if (role == "doctor") profession.name else name).trim(), if (model.arabic) "ar" else "en", outside,
                        if (role == "patient") PatientDetails(born!!, details.treatment, details.cycler.trim()) else null,
                        if (role == "doctor") profession.details() else null,
                    ),
                )
                registered(contact, password)
            }
        }
    }
}

/** What a patient tells about themselves, as typed. */
data class Details(val birthDate: String, val treatment: String, val cycler: String) {
    val complete get() = birthDate.isNotBlank() && treatment.isNotEmpty()
    fun birthDateOrNull() = try { normalise("date", birthDate).ifEmpty { null } } catch (_: MistakeException) { null }
}

@Composable
fun rememberDetails(birthDate: String, treatment: String, cycler: String) = rememberSaveable(
    saver = androidx.compose.runtime.saveable.listSaver<androidx.compose.runtime.MutableState<Details>, String>(
        { listOf(it.value.birthDate, it.value.treatment, it.value.cycler) }, { mutableStateOf(Details(it[0], it[1], it[2])) },
    ),
) { mutableStateOf(Details(birthDate, treatment, cycler)) }

@Composable
fun DetailsBoxes(details: Details, change: (Details) -> Unit) {
    TextBox(T.birthDate(), details.birthDate, { change(details.copy(birthDate = it)) }, latin = true)
    Choice(T.treatment(), listOf("capd" to T.treatmentCapd(), "apd" to T.treatmentApd()), details.treatment) { change(details.copy(treatment = it)) }
    if (details.treatment == "apd") TextBox(T.cycler(), details.cycler, { change(details.copy(cycler = it)) })
}

@Composable
private fun ContactBox(contact: String, change: (String) -> Unit) =
    TextBox(T.contact(), contact, change, keyboard = KeyboardType.Email, latin = true)

@Composable
fun LanguageButton() {
    val model = LocalModel.current
    PlainButton(T.otherLanguage()) { model.useLanguage(!model.arabic) }
}

/** For testers, who may run their own server. */
@Composable
private fun ServerBox() {
    val model = LocalModel.current
    var typed by rememberText(model.server)
    val good = isServerAddress(typed)
    TextBox(T.server(), typed, { typed = it; if (isServerAddress(it)) model.useServer(it) }, latin = true, keyboard = KeyboardType.Uri,
        wrong = !good, hint = if (good) null else T.badServer())
}
