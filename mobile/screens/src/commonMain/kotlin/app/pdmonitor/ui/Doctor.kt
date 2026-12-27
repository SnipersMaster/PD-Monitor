package app.pdmonitor.ui

import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.key
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.platform.LocalUriHandler
import app.pdmonitor.core.DoctorDetails
import app.pdmonitor.core.DoctorProfile
import app.pdmonitor.core.KINDS
import app.pdmonitor.core.MistakeException
import app.pdmonitor.core.Note
import app.pdmonitor.core.PatientProfile
import app.pdmonitor.core.Plan
import app.pdmonitor.core.Relationship
import app.pdmonitor.core.Status
import app.pdmonitor.core.SubmissionSummary
import app.pdmonitor.core.normalise
import app.pdmonitor.core.shown
import app.pdmonitor.core.webPage
import kotlinx.coroutines.async
import kotlinx.coroutines.coroutineScope
import kotlinx.datetime.LocalDate
import kotlinx.datetime.yearsUntil

// The pages of a doctor. Nothing about a patient is kept on the phone: every page asks the server again.

private class DoctorHome(
    val profile: DoctorProfile, val names: Map<Long, String>, val review: List<SubmissionSummary>, val moreToReview: Int,
    val asked: List<SubmissionSummary>, val unread: Int, val patients: Int,
)

@Composable
fun DoctorHomePage() {
    val model = LocalModel.current
    val navigator = LocalNavigator.current
    var unread by remember { mutableStateOf(0) }
    PageFrame(T.appName(), actions = { MessagesButton(unread) }) {
        Hint(T.trial(), Warn)
        Load(load = {
            coroutineScope {
                val profile = async { model.api.doctorProfile() }
                val people = async { model.api.relationships() }
                val patients = async { model.api.patients() }
                val review = async { model.api.submissions(status = Status.SUBMITTED) }
                val asked = async { model.api.submissions(status = Status.QUESTION) }
                val messages = async { model.api.messages(unread = true) }
                val names = people.await().filter { it.status == "active" }.associate { it.patient to it.patientName.orEmpty() }
                DoctorHome(
                    profile.await(), names, review.await().results, review.await().run { count - results.size },
                    asked.await().results, messages.await().count, patients.await().count,
                )
            }
        }) { data, _ ->
            LaunchedEffect(data) { unread = data.unread }
            val blocked = data.profile.blocked()
            if (blocked != null) OpenCard(blocked(), T.myVerification(), WarnPale) { navigator.open(Screen.Verification) }
            // The platform can ask doctors for two-step sign-in, which is set up on the web page.
            else if (data.patients == 0 && data.names.isNotEmpty() && model.user?.twoStep == false) WebCard(T.needsTwoStep(), "account/two-step")
            else if (data.names.isEmpty()) Block { Text(T.noPatientsYet()); BigButton(T.askForAccess()) { navigator.tab(Screen.People) } }

            if (blocked == null && data.patients > 0) {
                Heading(if (data.review.isEmpty()) T.toReview() else T.toReviewCount(data.review.size + data.moreToReview))
                if (data.review.isEmpty()) Hint(T.nothingToReview())
                data.review.forEach { DoctorReadingCard(it, data.names[it.patient], status = false) }
                if (data.moreToReview > 0) Hint(T.moreToReview(data.moreToReview))
                if (data.asked.isNotEmpty()) Heading(T.questionsOpen())
                data.asked.forEach { DoctorReadingCard(it, data.names[it.patient], status = false) }
            }
            Hint(T.notWatchedDoctor())
        }
    }
}

/** Why this doctor cannot see records now, by the server's own rule. */
private fun DoctorProfile.blocked(): Words? = when {
    verification != "verified" -> T.verifyFirst
    licenseExpiresOn == null || LocalDate.parse(licenseExpiresOn!!) < today() -> T.licensePassed
    else -> null
}

@Composable
fun DoctorReadingCard(reading: SubmissionSummary, patient: String?, status: Boolean = true) {
    val navigator = LocalNavigator.current
    val kind = T.kind(reading.kind)()
    OpenCard(
        patient?.ifEmpty { null } ?: kind,
        (if (patient.isNullOrEmpty()) "" else "$kind\n") + date(reading.date ?: reading.createdAt) + if (status) "\n" + T.doctorStatus(reading.status)() else "",
        if (reading.status == Status.SUBMITTED) WarnPale else Color.White,
    ) { navigator.open(Screen.Reading(reading.id)) }
}

/** Opens one of the server's web pages in the phone's browser. */
@Composable
fun WebCard(text: String, path: String) {
    val address = webPage(LocalModel.current.server, path) ?: return
    val browser = LocalUriHandler.current
    val action = rememberAction()
    Block {
        Text(text)
        Text("\u2066$address\u2069", color = Main)
        action.Error()
        BigButton(T.openWeb()) { action.run { browser.openUri(address) } }
    }
}

// ---- Patients ----

@Composable
fun MyPatientsPage() {
    val model = LocalModel.current
    val navigator = LocalNavigator.current
    var typed by rememberText()
    var search by rememberText()
    PageFrame(T.myPatients()) {
        TextBox(T.searchPatients(), typed, { typed = it; if (it.isBlank()) search = "" })
        if (typed.trim() != search) SecondButton(T.search()) { search = typed.trim() }
        key(search) {
            Paged(load = { model.api.patients(it, search) }, none = if (search.isEmpty()) T.noPatientsYet else T.noSuchPatient) { patients ->
                patients.forEach { patient -> OpenCard(patient.name, T.treatmentShort(patient.treatmentType)()) { navigator.open(Screen.Patient(patient.id)) } }
            }
        }
        AskForAccess()
    }
}

@Composable
private fun AskForAccess() {
    val model = LocalModel.current
    val action = rememberAction()
    var code by rememberText()
    var organization by rememberText()
    var asked by rememberSaveable { mutableStateOf(false) }
    Load(load = { model.api.relationships() to model.api.doctorProfile() }) { (people, profile), again ->
        val waiting = people.filter { it.status == "pending" }
        if (waiting.isNotEmpty()) Heading(T.waitingForPatient())
        waiting.forEach { person ->
            Block {
                Hint(T.askedOn(date(person.requestedAt, withTime = true), date(person.expiresAt.orEmpty())))
                PlainButton(T.withdraw(), !action.busy) { action.run { model.api.endAccess(person.id); again() } }
            }
        }
        Heading(T.askForAccess())
        val blocked = profile.blocked()
        if (blocked != null) Hint(blocked()) else Block {
            Hint(T.askForAccessHint())
            TextBox(T.codeFromPatient(), code, { code = it.uppercase(); asked = false }, latin = true)
            val chosen = organization.ifEmpty { profile.organizations.first() }
            if (profile.organizations.size > 1) Choice(T.onBehalfOf(), profile.organizations.map { it to it }, chosen) { organization = it }
            if (asked) Notice(T.patientAsked(), Good, GoodPale)
            action.Error()
            BigButton(T.askForAccess(), code.isNotBlank(), action.busy) {
                action.run {
                    model.api.useInvitation(code.trim(), chosen)
                    code = ""
                    asked = true
                    again()
                }
            }
        }
    }
}

private class PatientData(
    val patient: PatientProfile, val link: Relationship?, val latest: List<SubmissionSummary>, val more: Boolean,
    val plans: List<Plan>, val notes: List<Note>, val doctor: String,
)

@Composable
fun PatientPage(id: Long) {
    val model = LocalModel.current
    val navigator = LocalNavigator.current
    val action = rememberAction()
    var title by remember { mutableStateOf("") }
    var leaving by remember { mutableStateOf(false) }
    PageFrame(title, navigator::back) {
        Load(load = {
            coroutineScope {
                val patient = async { model.api.patient(id) }
                val people = async { model.api.relationships() }
                val latest = async { model.api.submissions(patient = id) }
                val plans = async { model.api.plans(id) }
                val notes = async { model.api.notes(id) }
                val doctor = async { model.api.doctorProfile() }
                PatientData(
                    patient.await(), people.await().firstOrNull { it.patient == id && it.status == "active" },
                    latest.await().results.take(5), latest.await().count > 5, plans.await(), notes.await(), doctor.await().legalName,
                )
            }
        }) { data, again ->
            LaunchedEffect(data) { title = data.patient.name }
            Block {
                val born = data.patient.birthDate
                Fact(T.age(), "${LocalDate.parse(born).yearsUntil(today())}")
                Fact(T.born(), date(born))
                Fact(T.treatment(), T.treatmentShort(data.patient.treatmentType)())
                if (data.patient.cyclerModel.isNotEmpty()) Fact(T.cyclerModel(), data.patient.cyclerModel)
                data.link?.decidedAt?.let { Fact(T.accessSince(), date(it)) }
            }
            OpenCard(T.trends(), T.trendsText()) { navigator.open(Screen.Trends(id)) }

            Heading(T.history())
            if (data.latest.isEmpty()) Hint(T.none())
            data.latest.forEach { DoctorReadingCard(it, null) }
            if (data.more) SecondButton(T.allReadings()) { navigator.open(Screen.PatientReadings(id)) }

            Heading(T.planTitle())
            Plans(id, data.patient.treatmentType, data.plans, again)
            Heading(T.notes())
            Notes(id, null, data.notes, data.doctor, again)

            if (data.patient.changes.isNotEmpty()) {
                Heading(T.profileChanges())
                Block {
                    data.patient.changes.forEach { change ->
                        @Composable fun words(value: String) = when {
                            value.isEmpty() -> "–"
                            change.field == "treatment_type" -> T.treatmentShort(value)()
                            change.field == "birth_date" -> date(value)
                            else -> value
                        }
                        Hint("${date(change.at)}\n${T.profileField(change.field)()}: ${T.changedFrom(words(change.old), words(change.new))}")
                    }
                }
            }
            action.Error()
            data.link?.let { link ->
                PlainButton(T.leavePatient(), !action.busy, danger = true) { leaving = true }
                if (leaving) Ask(T.leavePatientAsk(), T.leavePatient(), close = { leaving = false }) {
                    action.run { model.api.endAccess(link.id); navigator.back() }
                }
            }
        }
    }
}

@Composable
fun PatientReadingsPage(id: Long) {
    val model = LocalModel.current
    val navigator = LocalNavigator.current
    var kind by rememberText()
    var status by rememberText()
    PageFrame(T.history(), navigator::back) {
        Chips(listOf("" to T.all()) + KINDS.map { it to T.kindShort(it)() }, kind) { kind = it }
        Chips(listOf("" to T.all()) + listOf(Status.SUBMITTED, Status.QUESTION, Status.REVIEWED).map { it to T.doctorStatus(it)() }, status) { status = it }
        key(kind, status) {
            Paged(load = { page -> model.api.submissions(page, status.ifEmpty { null }, id, kind.ifEmpty { null }) }) { readings ->
                readings.forEach { DoctorReadingCard(it, null) }
            }
        }
    }
}

// ---- Plans and notes ----

@Composable
private fun Plans(patient: Long, treatment: String, plans: List<Plan>, again: () -> Unit) {
    val model = LocalModel.current
    val action = rememberAction()
    var earlier by rememberSaveable { mutableStateOf(false) }
    var writing by rememberSaveable { mutableStateOf(false) }
    if (plans.isEmpty()) Hint(T.noPlan())
    (if (earlier) plans else plans.take(1)).forEach { plan ->
        Block {
            Text(T.treatmentShort(plan.treatmentType)(), style = MaterialTheme.typography.titleMedium)
            Text(plan.text)
            Hint(T.planFrom(date(plan.startsOn), plan.author?.name.orEmpty()))
        }
    }
    if (plans.size > 1 && !earlier) PlainButton(T.earlierPlans()) { earlier = true }
    if (!writing) SecondButton(T.newPlan()) { writing = true } else Block {
        var kind by rememberText(treatment)
        var from by rememberText(shown("date", today().toString()))
        var text by rememberText()
        val wrongDate = T.problem("DATE")()
        Choice(T.treatment(), listOf("capd", "apd").map { it to T.treatmentShort(it)() }, kind) { kind = it }
        TextBox(T.planStart(), from, { from = it }, latin = true)
        TextBox(T.plan(), text, { if (it.length <= 5000) text = it }, lines = 4)
        action.Error()
        BigButton(T.savePlan(), text.isNotBlank() && from.isNotBlank(), action.busy) {
            action.run {
                val day = try { normalise("date", from) } catch (_: MistakeException) {
                    action.error = wrongDate
                    return@run
                }
                model.api.addPlan(patient, kind, day, text.trim())
                writing = false
                again()
            }
        }
        PlainButton(T.cancel(), !action.busy) { writing = false }
    }
}

/** Notes about a patient, or about one [submission]. [doctor] is who may change their own notes here. */
@Composable
fun Notes(patient: Long, submission: String?, notes: List<Note>, doctor: String, again: () -> Unit) {
    val model = LocalModel.current
    var writing by rememberSaveable { mutableStateOf(false) }
    var changing by rememberSaveable { mutableStateOf(0L) }
    if (notes.isEmpty()) Hint(T.noNotes())
    notes.forEach { note ->
        val now = note.versions.firstOrNull() ?: return@forEach
        if (changing == note.id) {
            NoteBox(now.text, note.shared, { changing = 0 }) { text, shared -> model.api.changeNote(note.id, text, shared); changing = 0; again() }
            return@forEach
        }
        Block {
            Text(now.text)
            Hint("${note.author?.name.orEmpty()}, ${date(now.at, withTime = true)}")
            if (note.shared) Tag(T.patientReads())
            if (note.versions.size > 1) {
                var earlier by rememberSaveable(note.id) { mutableStateOf(false) }
                if (!earlier) PlainButton(T.earlierText()) { earlier = true }
                else note.versions.drop(1).forEach { Hint("${date(it.at, withTime = true)}\n${it.text}") }
            }
            if (note.author?.name == doctor) PlainButton(T.changeNote()) { changing = note.id }
        }
    }
    if (!writing) SecondButton(T.writeNote()) { writing = true }
    else NoteBox("", false, { writing = false }) { text, shared -> model.api.addNote(patient, text, shared, submission); writing = false; again() }
}

@Composable
private fun NoteBox(start: String, startShared: Boolean, cancel: () -> Unit, save: suspend (String, Boolean) -> Unit) = Block {
    val action = rememberAction()
    var text by rememberText(start)
    var shared by rememberSaveable { mutableStateOf(startShared) }
    TextBox(T.note(), text, { if (it.length <= 5000) text = it }, lines = 3)
    Tick(T.patientMayRead(), shared) { shared = it }
    if (start.isNotEmpty()) Hint(T.earlierKept())
    action.Error()
    BigButton(T.saveNote(), text.isNotBlank(), action.busy) { action.run { save(text.trim(), shared) } }
    PlainButton(T.cancel(), !action.busy, action = cancel)
}

// ---- The doctor's own details ----

/** What a doctor tells about themselves, as typed. One organization on each line. */
data class Profession(val name: String = "", val number: String = "", val specialty: String = "", val organizations: String = "") {
    private val places get() = organizations.lines().map { it.trim() }.filter { it.isNotEmpty() }
    val complete get() = name.isNotBlank() && number.isNotBlank() && specialty.isNotBlank() && places.isNotEmpty()
    fun details() = DoctorDetails(name.trim(), number.trim(), specialty.trim(), places)
}

@Composable
fun rememberProfession(start: Profession = Profession()) = rememberSaveable(
    saver = androidx.compose.runtime.saveable.listSaver<androidx.compose.runtime.MutableState<Profession>, String>(
        { listOf(it.value.name, it.value.number, it.value.specialty, it.value.organizations) },
        { mutableStateOf(Profession(it[0], it[1], it[2], it[3])) },
    ),
) { mutableStateOf(start) }

@Composable
fun ProfessionBoxes(profession: Profession, change: (Profession) -> Unit) {
    TextBox(T.legalName(), profession.name, { change(profession.copy(name = it)) })
    TextBox(T.registrationNumber(), profession.number, { change(profession.copy(number = it)) }, latin = true)
    TextBox(T.specialty(), profession.specialty, { change(profession.copy(specialty = it)) })
    TextBox(T.organizations(), profession.organizations, { change(profession.copy(organizations = it)) }, lines = 2, hint = T.organizationsHint())
}

@Composable
fun VerificationPage() {
    val navigator = LocalNavigator.current
    val model = LocalModel.current
    PageFrame(T.myVerification(), navigator::back) {
        Load(load = { model.api.doctorProfile() }) { profile, again ->
            val good = profile.blocked() == null
            Tag(T.verification(profile.verification)(), if (good) Good else Warn, if (good) GoodPale else WarnPale)
            profile.licenseExpiresOn?.let { Hint(T.licenseUntil(date(it))) }
            when (profile.verification) {
                "incomplete" -> Text(T.sendLicense())
                "pending" -> Text(T.beingChecked())
                "verified" -> profile.blocked()?.let { Notice(it(), Warn, WarnPale) }
                else -> profile.decisions.maxByOrNull { Instant(it.at) }?.reason?.takeIf { it.isNotEmpty() }?.let { Notice(it, Warn, WarnPale) }
            }
            if (profile.changedSinceVerified) Notice(T.detailsChanged(), Warn, WarnPale)
            Documents(profile, again)
            Details(profile, again)
        }
    }
}

private fun Instant(text: String) = kotlin.time.Instant.parse(text)

@Composable
private fun Documents(profile: DoctorProfile, again: () -> Unit) {
    val model = LocalModel.current
    val action = rememberAction()
    var kind by rememberText("license")
    var sent by rememberSaveable { mutableStateOf(false) }
    val failed = T.photoFailed()
    val notAllowed = T.noCamera()
    val photos = rememberPhotoSource { answer ->
        when (answer) {
            PhotoAnswer.Failed -> action.error = failed
            PhotoAnswer.NotAllowed -> action.error = notAllowed
            is PhotoAnswer.Taken -> action.run {
                answer.photos.forEach { model.api.addDocument(kind, it) }
                sent = true
                again()
            }
        }
    }
    Heading(T.documents())
    Block {
        profile.documents.forEach { Hint("${T.document(it.kind)()}, ${date(it.uploadedAt, withTime = true)}") }
        Choice(T.documentKind(), listOf("license", "specialty", "identity", "other").map { it to T.document(it)() }, kind) { kind = it; sent = false }
        Hint(T.documentHint())
        if (sent) Notice(T.documentSent(), Good, GoodPale)
        action.Error()
        if (photos.hasCamera) BigButton(T.photographDocument(), busy = action.busy, icon = Icons.camera) { sent = false; photos.take() }
        SecondButton(T.choosePhoto(), !action.busy) { sent = false; photos.choose() }
    }
}

@Composable
private fun Details(profile: DoctorProfile, again: () -> Unit) {
    val model = LocalModel.current
    val action = rememberAction()
    var typed by rememberProfession(Profession(profile.legalName, profile.registrationNumber, profile.specialty, profile.organizations.joinToString("\n")))
    var saved by rememberSaveable { mutableStateOf(false) }
    Heading(T.professionalDetails())
    Block {
        ProfessionBoxes(typed) { typed = it; saved = false }
        if (saved) Notice(T.saved(), Good, GoodPale)
        action.Error()
        BigButton(T.save(), typed.complete, action.busy) { action.run { model.api.updateDoctor(typed.details()); saved = true; again() } }
    }
}
