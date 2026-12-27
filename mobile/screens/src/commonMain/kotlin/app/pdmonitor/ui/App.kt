package app.pdmonitor.ui

import androidx.compose.foundation.background
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.WindowInsets
import androidx.compose.foundation.layout.WindowInsetsSides
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.ime
import androidx.compose.foundation.layout.only
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.safeDrawing
import androidx.compose.foundation.layout.windowInsetsPadding
import androidx.compose.material3.Icon
import androidx.compose.material3.LocalContentColor
import androidx.compose.material3.LocalTextStyle
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.NavigationBar
import androidx.compose.material3.NavigationBarItem
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.CompositionLocalProvider
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.collectAsState
import androidx.compose.runtime.getValue
import androidx.compose.runtime.key
import androidx.compose.runtime.mutableStateListOf
import androidx.compose.runtime.saveable.Saver
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.saveable.rememberSaveableStateHolder
import androidx.compose.runtime.staticCompositionLocalOf
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.LocalDensity
import androidx.compose.ui.platform.LocalLayoutDirection
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.unit.LayoutDirection
import androidx.compose.ui.unit.dp
import app.pdmonitor.core.AppJson
import kotlinx.coroutines.delay
import kotlinx.serialization.Serializable
import kotlinx.serialization.builtins.ListSerializer

@Serializable
sealed interface Screen {
    @Serializable data object Home : Screen
    @Serializable data object History : Screen
    @Serializable data object People : Screen
    @Serializable data object Settings : Screen
    @Serializable data object Messages : Screen
    @Serializable data class New(val kind: String, val patient: Long?, val patientName: String) : Screen
    @Serializable data class Photos(val item: String) : Screen
    @Serializable data class Typing(val item: String) : Screen
    @Serializable data class Sending(val item: String) : Screen
    @Serializable data class Result(val outcome: Outcome) : Screen
    @Serializable data class Reading(val id: String) : Screen
    @Serializable data class Correct(val id: String) : Screen
    @Serializable data object Notes : Screen
    @Serializable data class Patient(val id: Long) : Screen
    @Serializable data class PatientReadings(val id: Long) : Screen
    @Serializable data class Trends(val id: Long) : Screen
    @Serializable data object Verification : Screen
    @Serializable data object Details : Screen
    @Serializable data object Password : Screen
    @Serializable data object CloseAccount : Screen
}

@Serializable
enum class Outcome { SENT, LATER, FOR_PATIENT }

private val TABS: List<Screen> = listOf(Screen.Home, Screen.History, Screen.People, Screen.Settings)
private val DOCTOR_TABS = TABS - Screen.History // readings are opened from the patient

/** Which page is open, and the ones below it. */
class Navigator(start: List<Screen>) {
    val stack = mutableStateListOf<Screen>().apply { addAll(start) }
    val now get() = stack.last()

    fun open(screen: Screen) { stack.add(screen) }
    fun replace(screen: Screen) { stack[stack.lastIndex] = screen }
    fun back() { if (stack.size > 1) stack.removeAt(stack.lastIndex) }

    fun tab(screen: Screen) {
        stack.clear()
        stack.add(Screen.Home)
        if (screen != Screen.Home) stack.add(screen)
    }

    companion object {
        private val type = ListSerializer(Screen.serializer())

        // Android may stop the app while the camera is open; the pages come back from this.
        val saver = Saver<Navigator, String>(
            { AppJson.encodeToString(type, it.stack.toList()) }, { Navigator(AppJson.decodeFromString(type, it)) },
        )
    }
}

val LocalNavigator = staticCompositionLocalOf<Navigator> { error("No navigator") }

@Composable
fun App(model: AppModel) {
    val direction = if (model.arabic) LayoutDirection.Rtl else LayoutDirection.Ltr
    CompositionLocalProvider(LocalModel provides model, LocalArabic provides model.arabic, LocalLayoutDirection provides direction) {
        AppTheme(model.arabic) {
            CompositionLocalProvider(LocalContentColor provides Ink, LocalTextStyle provides MaterialTheme.typography.bodyLarge) {
                Column(Modifier.fillMaxSize().background(Page).windowInsetsPadding(WindowInsets.safeDrawing.only(WindowInsetsSides.Horizontal + WindowInsetsSides.Top))) {
                    val signedIn by model.signedIn.collectAsState()
                    // Another account starts with fresh pages.
                    if (signedIn) key(model.user?.id) { SignedIn(model) } else Box(Modifier.bottomSpace()) { SignedOut() }
                }
            }
        }
    }
}

@Composable
private fun Modifier.bottomSpace() = windowInsetsPadding(WindowInsets.safeDrawing.only(WindowInsetsSides.Bottom))

@Composable
private fun SignedIn(model: AppModel) {
    val navigator = rememberSaveable(saver = Navigator.saver) { Navigator(listOf(Screen.Home)) }
    val pages = rememberSaveableStateHolder()

    LaunchedEffect(Unit) {
        try {
            model.fields() // kept on the phone, so that typing works without a connection from the first day
            model.tellLanguage()
        } catch (_: Exception) {
            // tried again the next time
        }
    }
    LaunchedEffect(Unit) {
        while (true) {
            if (model.waiting) try { model.sendWaiting() } catch (_: Exception) { }
            delay(20_000)
        }
    }

    CompositionLocalProvider(LocalNavigator provides navigator) {
        val tab = navigator.now in TABS
        val typing = WindowInsets.ime.getBottom(LocalDensity.current) > 0
        Column(Modifier.fillMaxSize()) {
            Box(Modifier.weight(1f).then(if (tab) Modifier else Modifier.bottomSpace())) {
                val screen = navigator.now
                pages.SaveableStateProvider("${navigator.stack.size} $screen") { Show(screen) }
            }
            if (tab && !typing) Tabs(navigator)
        }
    }
}

@Composable
private fun Tabs(navigator: Navigator) = NavigationBar(tonalElevation = 0.dp) {
    val doctor = LocalModel.current.user?.isDoctor == true
    for (screen in if (doctor) DOCTOR_TABS else TABS) {
        val (label, icon) = when (screen) {
            Screen.Home -> T.home to Icons.home
            Screen.History -> T.history to Icons.list
            Screen.People -> (if (doctor) T.myPatients else T.people) to Icons.people
            else -> T.settings to Icons.settings
        }
        NavigationBarItem(
            navigator.now == screen, { navigator.tab(screen) }, { Icon(icon, null) },
            label = { Text(label(), textAlign = TextAlign.Center, maxLines = 1) },
        )
    }
}

@Composable
private fun Show(screen: Screen) {
    val navigator = LocalNavigator.current
    val doctor = LocalModel.current.user?.isDoctor == true
    if (screen in TABS && screen != Screen.Home) SystemBack { navigator.tab(Screen.Home) }
    when (screen) {
        Screen.Home -> if (doctor) DoctorHomePage() else HomePage()
        Screen.History -> HistoryPage()
        Screen.People -> if (doctor) MyPatientsPage() else PeoplePage()
        Screen.Settings -> SettingsPage()
        Screen.Messages -> MessagesPage()
        is Screen.New -> NewPage(screen)
        is Screen.Photos -> PhotosPage(screen.item)
        is Screen.Typing -> TypingPage(screen.item)
        is Screen.Sending -> SendingPage(screen.item)
        is Screen.Result -> ResultPage(screen.outcome)
        is Screen.Reading -> if (doctor) ReviewPage(screen.id) else ReadingPage(screen.id)
        is Screen.Correct -> CorrectPage(screen.id)
        Screen.Notes -> NotesPage()
        is Screen.Patient -> PatientPage(screen.id)
        is Screen.PatientReadings -> PatientReadingsPage(screen.id)
        is Screen.Trends -> TrendsPage(screen.id)
        Screen.Verification -> VerificationPage()
        Screen.Details -> DetailsPage()
        Screen.Password -> PasswordPage()
        Screen.CloseAccount -> CloseAccountPage()
    }
}
