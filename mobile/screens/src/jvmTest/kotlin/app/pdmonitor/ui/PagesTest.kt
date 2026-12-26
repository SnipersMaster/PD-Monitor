package app.pdmonitor.ui

import androidx.compose.ui.ExperimentalComposeUiApi
import androidx.compose.ui.graphics.asSkiaBitmap
import androidx.compose.ui.test.ComposeUiTest
import androidx.compose.ui.test.ExperimentalTestApi
import androidx.compose.ui.test.captureToImage
import androidx.compose.ui.test.hasSetTextAction
import androidx.compose.ui.test.hasText
import androidx.compose.ui.test.isRoot
import androidx.compose.ui.test.onAllNodesWithText
import androidx.compose.ui.test.onFirst
import androidx.compose.ui.test.performClick
import androidx.compose.ui.test.performScrollTo
import androidx.compose.ui.test.performTextReplacement
import androidx.compose.ui.test.runSkikoComposeUiTest
import androidx.compose.ui.geometry.Size
import androidx.compose.ui.unit.Density
import app.pdmonitor.core.Status
import app.pdmonitor.core.Vault
import java.io.File
import kotlin.test.Test
import kotlin.test.assertEquals
import kotlin.test.assertTrue
import kotlinx.coroutines.runBlocking
import okio.Path.Companion.toOkioPath
import org.jetbrains.skia.EncodedImageFormat
import org.jetbrains.skia.Image

/**
 * Uses the pages as a person would, against a real server filled by `manage.py demo` (PD_SERVER).
 * Pictures of the pages go to PD_PICTURES when that names a folder.
 */
@OptIn(ExperimentalTestApi::class, ExperimentalComposeUiApi::class)
class PagesTest {
    private val server = System.getenv("PD_SERVER").orEmpty()
    private val password = System.getenv("TRIAL_PASSWORD") ?: "try the platform"

    private class TestPlatform(override val server: String, override val arabic: Boolean) : Platform {
        override val folder = kotlin.io.path.createTempDirectory("pd").toFile().toOkioPath()
        override val vault = object : Vault {
            override fun lock(plain: ByteArray) = plain
            override fun open(locked: ByteArray) = locked
        }
        override var secret: String? = null
        override val device = "Test"
        override val version = "test"
        override val serverCanChange = true
    }

    private inner class Phone(private val test: ComposeUiTest, private val arabic: Boolean = false, address: String = server) {
        val model = AppModel(TestPlatform(address, arabic))
        fun words(text: Words, vararg with: Any) = text.fill(arabic, *with)

        fun see(text: String) = test.waitUntil("\"$text\" is shown", 20_000) { test.onAllNodesWithText(text, substring = true).fetchSemanticsNodes().isNotEmpty() }
        fun see(text: Words, vararg with: Any) = see(words(text, *with))

        fun tap(text: String) {
            see(text)
            val node = test.onAllNodesWithText(text).onFirst()
            try { node.performScrollTo() } catch (_: AssertionError) { } // not in the part that scrolls
            node.performClick()
            test.waitForIdle()
        }
        fun tap(text: Words, vararg with: Any) = tap(words(text, *with))

        fun type(label: String, text: String) {
            see(label)
            test.onAllNodes(hasSetTextAction() and hasText(label, substring = true)).onFirst().performScrollTo().performTextReplacement(text)
            test.waitForIdle()
        }

        fun signIn(contact: String) {
            type(words(T.contact), contact)
            type(words(T.password), password)
            test.onAllNodesWithText(words(T.signIn))[1].performScrollTo().performClick()
            see(T.sendNew)
        }

        fun picture(name: String) {
            test.waitForIdle()
            val folder = System.getenv("PD_PICTURES") ?: return
            val image = test.onAllNodes(isRoot()).onFirst().captureToImage()
            File(folder, "$name.png").writeBytes(Image.makeFromBitmap(image.asSkiaBitmap()).encodeToData(EncodedImageFormat.PNG)!!.bytes)
        }
    }

    private fun page(test: ComposeUiTest.() -> Unit) {
        if (server.isEmpty()) return println("Skipped: PD_SERVER is not set")
        runSkikoComposeUiTest(Size(1080f, 2280f), Density(2.625f)) { test() }
    }

    private fun sample(name: String) = File("../../static/web/samples/$name").readBytes()

    @Test
    fun `a CAPD photo is taken, checked and sent`() = page {
        val phone = Phone(this)
        setContent { App(phone.model) }
        phone.picture("en-1-sign-in")
        phone.signIn("patient1@example.com")
        phone.picture("en-2-home")
        phone.tap(T.capdHint)
        phone.picture("en-3-new")
        testPhotos = { PhotoAnswer.Taken(listOf(sample("capd-english.jpg"))) }
        phone.tap(T.takePhoto)
        phone.see(T.sendPhotos)
        phone.picture("en-4-photo")
        phone.tap(T.sendPhotos)
        phone.see(T.check)
        phone.see(T.checkHint)
        Thread.sleep(1500)
        phone.picture("en-5-check")
        phone.tap(T.confirmSend) // refused as long as a value needs attention, otherwise it goes
        repeat(20) {
            waitForIdle()
            val marked = listOf(T.right, T.unknown).firstOrNull { onAllNodesWithText(phone.words(it)).fetchSemanticsNodes().isNotEmpty() }
            if (marked != null) phone.tap(marked)
        }
        phone.picture("en-6-checked")
        if (onAllNodesWithText(phone.words(T.confirmSend)).fetchSemanticsNodes().isNotEmpty()) phone.tap(T.confirmSend)
        waitUntil("sent or a second look", 20_000) {
            listOf(T.sentTitle.get(false), T.sendAsTheyAre.get(false)).any { onAllNodesWithText(it).fetchSemanticsNodes().isNotEmpty() }
        }
        if (onAllNodesWithText(phone.words(T.sendAsTheyAre)).fetchSemanticsNodes().isNotEmpty()) {
            phone.picture("en-7-second-look")
            phone.tap(T.sendAsTheyAre)
        }
        phone.see(T.sentTitle)
        phone.picture("en-8-sent")
        assertEquals(Status.SUBMITTED, runBlocking { phone.model.api.submissions().results.first().status })
        assertTrue(phone.model.outbox.items.value.isEmpty())
    }

    @Test
    fun `typed readings are sent in Arabic`() = page {
        val phone = Phone(this, arabic = true)
        setContent { App(phone.model) }
        phone.signIn("patient3@example.com")
        phone.picture("ar-1-home")
        phone.tap(T.measurementHint)
        phone.tap(T.typeIn)
        phone.see(T.typeHint)
        phone.tap(T.confirmSend)
        phone.see(T.problem("NO_READING"))
        phone.type("الضغط العلوي", "١٢٥")
        phone.type("الضغط السفلي", "79")
        phone.type("الوقت", "0730")
        phone.picture("ar-2-typing")
        phone.tap(T.confirmSend)
        phone.see(T.sentTitle)
        phone.tap(T.done)
        phone.tap(T.history)
        phone.see(T.status("submitted"))
        phone.picture("ar-3-history")
        phone.tap(T.people)
        phone.see(T.inviteDoctor)
        phone.picture("ar-4-team")
        phone.tap(T.inviteDoctor)
        phone.see(T.codeTitle)
        phone.picture("ar-5-code")
        phone.tap(T.settings)
        phone.picture("ar-6-settings")
        phone.tap("English")
        phone.see("Sign out on every phone")
        val sent = runBlocking { phone.model.api.submission(phone.model.api.submissions().results.first().id) }
        assertEquals("125", sent.observations.single { it.key == "bp_systolic" }.value)
        assertEquals("07:30", sent.observations.single { it.key == "measured_at" }.value)
        runBlocking { phone.model.api.updateMe(language = "ar") }
    }

    @Test
    fun `without a connection readings wait on the phone`() = page {
        val phone = Phone(this)
        setContent { App(phone.model) }
        phone.signIn("patient2@example.com")
        phone.tap(T.measurementHint)
        phone.model.useServer("http://localhost:9")
        phone.tap(T.typeIn)
        phone.type("Weight", "71.2")
        phone.tap(T.confirmSend)
        phone.see(T.laterTitle)
        phone.picture("en-9-later")
        phone.tap(T.done)
        phone.see(T.stateWaiting)
        phone.see(T.noConnection)
        phone.see(T.measurementHint)
        phone.picture("en-10-offline")
        phone.model.useServer(server)
        onAllNodesWithText(T.stateWaiting.get(false), substring = true).onFirst().performScrollTo().performClick()
        phone.see(T.sentTitle)
        assertTrue(phone.model.outbox.items.value.isEmpty())
    }

    @Test
    fun `a doctor's question is answered after a correction`() = page {
        val phone = Phone(this)
        setContent { App(phone.model) }
        // The demo asks one question, to one of the patients.
        val asked = (1..3).firstOrNull { number ->
            phone.signIn("patient$number@example.com")
            if (number == 3) phone.model.useLanguage(false)
            (onAllNodesWithText(T.status("clarification").get(false), substring = true).fetchSemanticsNodes().isNotEmpty()).also { found ->
                if (!found) { runBlocking { phone.model.signOut() }; waitForIdle() }
            }
        } ?: return@page println("Skipped: the question was already answered")
        val id = runBlocking { phone.model.api.submissions(status = Status.QUESTION).results.first().id }
        println("Question for patient $asked")
        onAllNodesWithText(T.status("clarification").get(false), substring = true).onFirst().performScrollTo().performClick()
        phone.see(T.question)
        phone.picture("en-11-question")
        phone.tap(T.correctFirst)
        phone.type("Drain volume", "2150")
        phone.tap(T.confirmSend)
        phone.see(T.yourAnswer)
        phone.type(T.yourAnswer.get(false), "I wrote it down wrong. It is corrected now.")
        phone.tap(T.sendAnswer)
        phone.see(T.status("submitted"))
        val now = runBlocking { phone.model.api.submission(id) }
        assertEquals("2150", now.observations.first { it.key == "capd_drain_volume" }.value)
        assertEquals("I wrote it down wrong. It is corrected now.", now.clarifications.last().answer)
    }
}
