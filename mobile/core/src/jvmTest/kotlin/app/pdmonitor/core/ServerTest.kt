package app.pdmonitor.core

import java.io.File
import kotlin.test.Test
import kotlin.test.assertContentEquals
import kotlin.test.assertEquals
import kotlin.test.assertTrue
import kotlin.time.Clock
import kotlinx.coroutines.delay
import kotlinx.coroutines.runBlocking
import kotlinx.datetime.DatePeriod
import kotlinx.datetime.TimeZoneContext
import kotlinx.datetime.minus
import kotlinx.datetime.todayIn
import okio.FileSystem
import okio.SYSTEM

/** The app's own client against a real server filled by `manage.py demo`. Set PD_SERVER to its address. */
class ServerTest {
    private val server = System.getenv("PD_SERVER").orEmpty()
    private val password = System.getenv("TRIAL_PASSWORD") ?: "try the platform"
    private val samples = File("../../static/web/samples")

    private val today = Clock.System.todayIn(TimeZoneContext.System.currentTimeZone())

    private fun withServer(test: suspend () -> Unit) {
        if (server.isEmpty()) println("Skipped: PD_SERVER is not set") else runBlocking { test() }
    }

    private inner class Phone {
        val store = MemoryStore()
        val api = Api(store, { server }, { "en" }, "Test")
        val outbox = Outbox(FileSystem.SYSTEM_TEMPORARY_DIRECTORY / newId(), FlipVault, api)
        suspend fun signIn(contact: String) = apply { api.signIn(contact, password, "") }
    }

    private inline fun refused(call: () -> Unit): ApiException = try {
        call()
        throw AssertionError("It was not refused")
    } catch (error: ApiException) {
        error
    }

    @Test
    fun `everything the screens load can be read`() = withServer {
        val api = Phone().signIn("patient1@example.com").api
        val me = api.me()
        assertTrue(me.isPatient)
        val profile = api.profile()
        assertEquals("capd", profile.treatmentType)
        assertEquals(profile, api.updateProfile(profile))
        assertEquals("en", api.updateMe(language = "en").language)
        assertTrue(api.fields().any { it.key == "capd_appearance" && it.choiceLabel("cloudy", true) == "عكر" })
        val list = api.submissions()
        assertTrue(list.results.isNotEmpty())
        list.results.take(3).forEach { api.submission(it.id) }
        api.messages(unread = true).results.take(1).let { api.markRead(it.map(Message::id)) }
        api.notes(profile.id)
        api.plans(profile.id)
        assertTrue(api.relationships().any { it.role == "doctor" && it.member.verified == true })
    }

    @Test
    fun `typed readings reach the server once`() = withServer {
        val phone = Phone().signIn("patient2@example.com")
        val fields = phone.api.fields()
        val form = ReadingForm.of("measurement", fields, emptyList())
            .type(Place("measured_on"), today.minus(DatePeriod(days = 1)).toString())
            .type(Place("bp_systolic"), "١٢٨").type(Place("bp_diastolic"), "81")
        assertTrue(form.problems(today).isEmpty())
        val item = OutboxItem(owner = 1, kind = "measurement", typed = true, values = form.changes(), createdAt = 0, state = OutboxState.WAITING)
        phone.outbox.save(item)
        val sent = phone.outbox.send(item.id, 1) as Delivery.Sent
        phone.outbox.save(item) // as if the phone had stopped before it noticed
        assertEquals(sent, phone.outbox.send(item.id, 1))
        val submission = phone.api.submission(sent.submission)
        assertEquals(Status.SUBMITTED, submission.status)
        assertEquals("128", submission.observations.single { it.key == "bp_systolic" }.value)
    }

    @Test
    fun `a photo is read, checked and confirmed`() = withServer {
        val phone = Phone().signIn("patient3@example.com")
        val picture = File(samples, "capd-english.jpg").readBytes()
        val item = OutboxItem(owner = 1, kind = "capd", createdAt = 0, state = OutboxState.WAITING)
        phone.outbox.save(item)
        phone.outbox.addPhoto(item.id, picture, "capd_log", 1)
        val id = (phone.outbox.send(item.id, 1) as Delivery.Check).submission
        var submission = phone.api.submission(id)
        repeat(60) {
            if (submission.status == Status.PROCESSING) {
                delay(1000)
                submission = phone.api.submission(id)
            }
        }
        assertEquals(Status.CHECK, submission.status)
        assertContentEquals(picture.copyOf(2), phone.api.photo(submission.photos.single().id).copyOf(2))

        var form = ReadingForm.of(submission, phone.api.fields())
        assertTrue(submission.observations.isNotEmpty(), "The photo gave no values")
        form = form.type(Place("capd_date"), today.toString())
        form.problems(today).forEach { (place, _) -> form = form.agree(place) }
        assertEquals(emptyMap<Place, Problem>(), form.problems(today))
        phone.api.saveValues(id, form.changes(), "From the test")
        val done = try {
            phone.api.confirm(id, false)
        } catch (error: ApiException) {
            assertEquals("look_again", error.code)
            phone.api.confirm(id, true)
        }
        assertEquals(Status.SUBMITTED, done.status)
        assertEquals("From the test", done.comment)
    }

    @Test
    fun `a caregiver asks with a code and the patient decides`() = withServer {
        val patient = Phone().signIn("patient2@example.com").api
        val carer = Phone().signIn("caregiver@example.com")
        patient.relationships().filter { it.role == "caregiver" && it.status in listOf("active") }.forEach { patient.endAccess(it.id) }
        val asked = carer.api.useInvitation(patient.invite("caregiver").code)
        assertEquals(null, asked.patientName)
        assertEquals("already_asked", refused { carer.api.useInvitation(patient.invite("caregiver").code) }.code)
        patient.invitations().forEach { patient.cancelInvitation(it.id) }
        patient.approve(asked.id, mayConfirm = false)

        val item = OutboxItem(owner = 2, kind = "measurement", patient = asked.patient, typed = true, createdAt = 0, state = OutboxState.WAITING,
            values = listOf(ValueItem("measured_on", 0, today.minus(DatePeriod(days = 2)).toString(), true), ValueItem("body_weight", 0, "70.5", true)))
        carer.outbox.save(item)
        val left = carer.outbox.send(item.id, 2) as Delivery.ForPatient
        assertEquals(Status.SUBMITTED, patient.confirm(left.submission, true).status)
        patient.endAccess(asked.id)
        assertEquals(404, refused { carer.api.submission(left.submission) }.status)
    }

    @Test
    fun `signing in and out`() = withServer {
        val phone = Phone()
        assertEquals("wrong_login", refused { phone.api.signIn("patient1@example.com", "not the password", "") }.code)
        phone.signIn("patient1@example.com")
        val stale = phone.store.tokens!!
        phone.store.tokens = stale.copy(access = "expired")
        phone.api.me()
        assertTrue(phone.store.tokens!!.refresh != stale.refresh)
        phone.api.signOut()
        assertEquals("signed_out", refused { phone.api.me() }.code)

        phone.api.register(Registration("patient", "test${System.nanoTime()}@example.com", "a long enough one", "Test", "ar",
            patient = PatientDetails("1970-01-01", "apd")))
        assertEquals("weak_password", refused { phone.api.register(Registration("caregiver", "x@example.com", "short", "Test", "en")) }.code)
    }

    @Test
    fun `a doctor works through a patient's record`() = withServer {
        val api = Phone().signIn("doctor@example.com").api
        assertTrue(api.me().isDoctor)
        val profile = api.doctorProfile()
        assertEquals("verified", profile.verification)
        assertEquals(listOf("Example Patient Two"), api.patients(search = "two").results.map { it.name })
        val patient = api.patients().results.first { it.name == "Example Patient One" }
        assertEquals(patient.birthDate, api.patient(patient.id).birthDate)
        assertEquals("active", api.relationships().first { it.patient == patient.id }.status)

        val trends = api.trends(patient.id, null)
        assertTrue(trends.ultrafiltration.size > 10 && trends.weight.size > 10 && trends.bloodPressure.size > 10)
        assertTrue(api.trends(patient.id, today.toString()).ultrafiltration.size <= 1)

        val waiting = api.submissions(status = Status.SUBMITTED, patient = patient.id, kind = "capd").results
        val asked = api.ask(waiting[0].id, "Is this right?")
        assertEquals(Status.QUESTION, asked.status)
        assertEquals("question_open", refused { api.review(asked.id) }.code)
        assertEquals(Status.REVIEWED, api.review(waiting[1].id).status)

        val note = api.addNote(patient.id, "Made-up note", shared = false, submission = waiting[1].id)
        val changed = api.changeNote(note.id, "Made-up note, changed", shared = true)
        assertEquals(listOf("Made-up note, changed", "Made-up note"), changed.versions.map { it.text })
        assertTrue(api.notes(patient.id).first { it.id == note.id }.shared)
        api.addPlan(patient.id, "capd", today.toString(), "Made-up plan")
        assertEquals("Made-up plan", api.plans(patient.id).first().text)
    }

    @Test
    fun `a doctor asks for access with the patient's code`() = withServer {
        val patient = Phone().signIn("patient2@example.com").api
        val doctor = Phone().signIn("new-doctor@example.com").api
        doctor.addDocument("license", File(samples, "capd-english.jpg").readBytes())
        val profile = doctor.doctorProfile()
        assertTrue(profile.documents.isNotEmpty())
        assertTrue(doctor.patients().results.isEmpty())
        // Not verified, so refused before the patient hears of it.
        refused { doctor.useInvitation(patient.invite("doctor").code, profile.organizations.first()) }
    }

    @Test
    fun `an administrator is sent to the web page`() = withServer {
        val error = refused { Phone().signIn("admin@example.com") }
        assertEquals("use_web", error.code)
    }
}
