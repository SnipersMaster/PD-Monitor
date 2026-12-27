package app.pdmonitor.patient

import android.content.Intent
import android.os.SystemClock
import androidx.test.ext.junit.runners.AndroidJUnit4
import androidx.test.platform.app.InstrumentationRegistry
import androidx.test.uiautomator.By
import androidx.test.uiautomator.BySelector
import androidx.test.uiautomator.UiDevice
import androidx.test.uiautomator.UiObject2
import androidx.test.uiautomator.Until
import java.io.ByteArrayOutputStream
import java.io.File
import java.util.regex.Pattern
import org.junit.After
import org.junit.Assert.assertTrue
import org.junit.Before
import org.junit.Test
import org.junit.runner.RunWith

/**
 * Uses the installed app on a phone or emulator, as a person would. Needs a server filled by `manage.py demo` at
 * the address the app was built for, and sample photos in the phone's gallery. See mobile/README.md.
 */
@RunWith(AndroidJUnit4::class)
class PhoneTest {
    private val instrumentation = InstrumentationRegistry.getInstrumentation()
    private val phone = UiDevice.getInstance(instrumentation)
    private val app = instrumentation.targetContext

    private fun find(what: BySelector): UiObject2 {
        val end = SystemClock.uptimeMillis() + WAIT
        while (SystemClock.uptimeMillis() < end) {
            phone.wait(Until.findObject(what), 1_000)?.let { return it }
            answerAndroid()
        }
        picture("missing")
        throw AssertionError("$what is not on the screen, but: ${onScreen()}")
    }

    /** Questions of Android itself: about notifications, and about its own apps when the emulator is slow. */
    private fun answerAndroid() {
        phone.findObject(By.text("Allow"))?.click()
        if (phone.hasObject(By.textContains("isn't responding"))) phone.findObject(By.text("Wait"))?.click()
    }

    private fun onScreen() = ByteArrayOutputStream().also { phone.dumpWindowHierarchy(it) }.toString()
        .let { Regex("""(?:text|content-desc|package)="([^"]+)"""").findAll(it) }.map { it.groupValues[1] }.distinct().joinToString(" | ")

    private fun tap(text: String) = find(By.text(text)).click()

    /** For what may be further down on the page. */
    private fun tapBelow(text: String) {
        repeat(8) {
            if (phone.hasObject(By.text(text))) return tap(text)
            phone.swipe(phone.displayWidth / 2, phone.displayHeight * 2 / 3, phone.displayWidth / 2, phone.displayHeight / 3, 30)
            phone.waitForIdle()
        }
        tap(text)
    }

    private fun type(field: Int, text: String) {
        find(By.clazz("android.widget.EditText"))
        phone.findObjects(By.clazz("android.widget.EditText"))[field].text = text
        phone.waitForIdle()
    }

    private fun picture(name: String) {
        val folder = InstrumentationRegistry.getArguments().getString("additionalTestOutputDir") ?: return
        phone.waitForIdle()
        phone.takeScreenshot(File(folder, "android-$name.png"))
    }

    private fun open() {
        app.startActivity(app.packageManager.getLaunchIntentForPackage(app.packageName)!!.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK or Intent.FLAG_ACTIVITY_CLEAR_TASK))
        phone.wait(Until.hasObject(By.pkg(app.packageName)), WAIT)
    }

    private fun signIn(contact: String, home: String = "Send new readings") {
        type(0, contact)
        type(1, "try the platform")
        picture("sign-in")
        phone.findObjects(By.text("Sign in")).last().click() // the first one is the heading
        find(By.textContains(home))
    }

    @Before
    fun start() = open()

    @After
    fun signOut() {
        phone.executeShellCommand("svc wifi enable")
        phone.executeShellCommand("svc data enable")
        // Leaves the page that a failed test stopped on.
        open()
        if (!phone.wait(Until.hasObject(By.text("Settings")), 15_000)) return
        tap("Settings")
        tapBelow("Sign out")
        phone.wait(Until.findObject(By.textContains("Signing out deletes them")), 2_000)?.let { tap("Sign out") }
        find(By.text("Password"))
    }

    @Test
    fun aPhotoIsReadAndCheckedOnThePhone() {
        signIn("patient1@example.com")
        picture("home")
        tapBelow("Your exchanges of one day")
        tap("Choose from my photos")
        val photo = By.desc(Pattern.compile("(?i)photo taken.*"))
        find(photo)
        phone.findObjects(photo).last().click() // the pictures that this test takes are newer
        phone.wait(Until.findObject(By.text(Pattern.compile("(?i)(add|done).*"))), 5_000)?.click()
        picture("photo")
        tapBelow("Send photos")
        find(By.textContains("Compare every value"))
        picture("check")
    }

    @Test
    fun readingsWrittenWithoutAConnectionAreSentLater() {
        signIn("patient2@example.com")
        phone.executeShellCommand("svc wifi disable")
        phone.executeShellCommand("svc data disable")
        tapBelow("From your home devices")
        tap("Type the values")
        find(By.textContains("Leave a box empty"))
        type(1, "0730") // the date is there already
        type(2, "128")
        type(3, "81")
        picture("typing")
        tapBelow("These values are right. Send.")
        find(By.text("Saved on this phone"))
        picture("saved")
        tap("Done")
        phone.executeShellCommand("svc wifi enable")
        phone.executeShellCommand("svc data enable")
        open()
        find(By.textContains("Send new readings"))
        assertTrue("Still waiting", phone.wait(Until.gone(By.textContains("Waiting for a connection")), 90_000))
        picture("later")
        tap("Readings")
        find(By.textContains("Blood pressure"))
        picture("history")
    }

    @Test
    fun aDoctorReviewsReadings() {
        signIn("doctor@example.com", "To review (")
        picture("doctor-home")
        tap("My patients")
        tap("Example Patient One")
        find(By.text("Birth date"))
        tap("Trends")
        find(By.textContains("Fluid removed each day"))
        find(By.textContains("Show as a table"))
        picture("doctor-trends")
        phone.pressBack()
        find(By.text("Birth date"))
        phone.pressBack()
        tap("Home")
        find(By.textContains("To review ("))
        phone.findObjects(By.textStartsWith("Example Patient")).first().click()
        tap("Mark as reviewed")
        find(By.text("Marked as reviewed."))
        picture("doctor-reviewed")
        phone.pressBack()
        find(By.textContains("To review"))
    }

    private companion object {
        const val WAIT = 40_000L
    }
}
