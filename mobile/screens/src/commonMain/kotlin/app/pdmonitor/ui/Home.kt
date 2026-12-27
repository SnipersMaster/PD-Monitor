package app.pdmonitor.ui

import androidx.compose.foundation.layout.size
import androidx.compose.material3.Badge
import androidx.compose.material3.BadgedBox
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.collectAsState
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateListOf
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.unit.dp
import app.pdmonitor.core.KINDS
import app.pdmonitor.core.Message
import app.pdmonitor.core.OutboxItem
import app.pdmonitor.core.OutboxState
import app.pdmonitor.core.PatientProfile
import app.pdmonitor.core.Relationship
import app.pdmonitor.core.Status
import app.pdmonitor.core.SubmissionSummary
import kotlin.time.Instant
import kotlinx.coroutines.async
import kotlinx.coroutines.coroutineScope

private class HomeData(
    val profile: PatientProfile?, val people: List<Relationship>, val latest: List<SubmissionSummary>, val unread: Int,
)

@Composable
fun HomePage() {
    val model = LocalModel.current
    val navigator = LocalNavigator.current
    val user = model.user ?: return
    val items by model.outbox.items.collectAsState()
    val mine = items.filter { it.owner == user.id }
    var unread by remember { mutableStateOf(0) }

    PageFrame(T.appName(), actions = { MessagesButton(unread) }) {
        Hint(T.trial(), Warn)
        // Shown without a connection too, and gone as soon as it is sent.
        if (mine.isNotEmpty()) Heading(T.waitingForYou())
        mine.forEach { UnsentCard(it) }

        Load(mine.size, failed = { StartReading() }, load = {
            coroutineScope {
                val profile = if (user.isPatient) async { model.api.profile() } else null
                val people = async { model.api.relationships() }
                val latest = async { model.api.submissions() }
                val messages = async { model.api.messages(unread = true) }
                HomeData(profile?.await(), people.await(), latest.await().results, messages.await().count)
            }
        }) { data, _ ->
            LaunchedEffect(data) {
                unread = data.unread
                model.keep(Known(data.profile?.treatmentType, data.people.filter { it.status == "active" }.map { KnownPatient(it.patient, it.patientName.orEmpty()) }))
            }
            val requests = if (user.isPatient) data.people.filter { it.status == "pending" } else emptyList()
            val open = data.latest.filter { it.status in listOf(Status.CHECK, Status.QUESTION, Status.PROCESSING, Status.PENDING) }
            if (mine.isEmpty() && (requests.isNotEmpty() || open.isNotEmpty())) Heading(T.waitingForYou())
            requests.forEach { OpenCard(T.asksAccess(it.member.name), null, WarnPale) { navigator.tab(Screen.People) } }
            open.forEach { ReadingCard(it) }

            StartReading()
            val sent = data.latest.filter { it !in open }.take(3)
            if (sent.isNotEmpty()) Heading(T.recent())
            sent.forEach { ReadingCard(it) }
        }
    }
}

@Composable
fun MessagesButton(unread: Int) {
    val navigator = LocalNavigator.current
    IconButton({ navigator.open(Screen.Messages) }, Modifier.size(52.dp)) {
        BadgedBox({ if (unread > 0) Badge { Text("$unread") } }) {
            Icon(Icons.bell, if (unread > 0) T.newMessages(unread) else T.messages(), tint = Main)
        }
    }
}

/** Also without a connection: readings are taken when they are taken. */
@Composable
private fun StartReading() {
    val model = LocalModel.current
    val navigator = LocalNavigator.current
    val patient = model.user?.isPatient ?: return
    val known = model.known ?: return
    if (!patient && known.patients.isEmpty()) {
        Block { Text(T.noPatients()); BigButton(T.enterCode()) { navigator.tab(Screen.People) } }
        return
    }
    Heading(T.sendNew())
    var chosen by rememberSaveable { mutableStateOf(0L) }
    val whom = if (patient) null else known.patients.firstOrNull { it.id == chosen } ?: known.patients.first()
    if (whom != null && known.patients.size > 1) Choice(T.forWhom(), known.patients.map { it.id to it.name }, whom.id) { chosen = it }
    // A patient sees their own treatment only. A caregiver is not told which one the patient has.
    KINDS.filter { known.treatment == null || it == known.treatment || it == "measurement" }.forEach { kind ->
        OpenCard(T.kind(kind)(), T.kindHint(kind)()) { navigator.open(Screen.New(kind, whom?.id, whom?.name.orEmpty())) }
    }
    Hint(T.notWatched())
}

@Composable
private fun UnsentCard(item: OutboxItem) {
    val navigator = LocalNavigator.current
    val state = when (item.state) {
        OutboxState.DRAFT -> T.stateDraft
        OutboxState.WAITING -> T.stateWaiting
        OutboxState.REFUSED -> T.stateRefused
    }
    val day = date(Instant.fromEpochMilliseconds(item.createdAt).toString(), withTime = true)
    val title = T.kind(item.kind)() + if (item.patientName.isEmpty()) "" else ": ${item.patientName}"
    OpenCard(title, "${state()}\n$day", WarnPale) {
        navigator.open(
            when {
                item.state == OutboxState.WAITING -> Screen.Sending(item.id)
                item.typed -> Screen.Typing(item.id)
                else -> Screen.Photos(item.id)
            },
        )
    }
}

@Composable
fun ReadingCard(reading: SubmissionSummary) {
    val navigator = LocalNavigator.current
    val attention = reading.status == Status.CHECK || reading.status == Status.QUESTION
    OpenCard(
        T.kind(reading.kind)(), "${date(reading.date ?: reading.createdAt)}\n${T.status(reading.status)()}",
        if (attention) WarnPale else Color.White,
    ) { navigator.open(Screen.Reading(reading.id)) }
}

@Composable
fun HistoryPage() = PageFrame(T.history()) {
    val model = LocalModel.current
    Paged(load = { model.api.submissions(it) }) { readings -> readings.forEach { ReadingCard(it) } }
}

/** A long list from the server, one page after another. */
@Composable
fun <V> Paged(load: suspend (Int) -> app.pdmonitor.core.Page<V>, none: Words = T.none, show: @Composable (List<V>) -> Unit) = Load(load = { load(1) }) { first, _ ->
    val rows = remember(first) { mutableStateListOf<V>().apply { addAll(first.results) } }
    var next by remember(first) { mutableStateOf(if (first.next == null) 0 else 2) }
    val action = rememberAction()
    if (rows.isEmpty()) Hint(none())
    show(rows)
    action.Error()
    if (next > 0) SecondButton(T.more(), !action.busy) {
        action.run {
            val page = load(next)
            rows.addAll(page.results)
            next = if (page.next == null) 0 else next + 1
        }
    }
}

@Composable
fun MessagesPage() {
    val model = LocalModel.current
    val navigator = LocalNavigator.current
    PageFrame(T.messages(), navigator::back) {
        Paged<Message>(load = { page ->
            model.api.messages(page).also { shown ->
                val unread = shown.results.filter { it.readAt == null }.map { it.id }
                if (unread.isNotEmpty()) model.api.markRead(unread)
            }
        }) { messages ->
            messages.forEach { message ->
                val open: (() -> Unit)? = when {
                    message.kind == "verification_decided" -> ({ navigator.open(Screen.Verification) })
                    message.resourceType == "submission" -> ({ navigator.open(Screen.Reading(message.resourceId)) })
                    message.resourceType == "relationship" -> ({ navigator.tab(Screen.People) })
                    else -> null
                }
                val at = date(message.at, withTime = true)
                val color = if (message.readAt == null) MainPale else Color.White
                if (open != null) OpenCard(message.text, at, color, open) else Block(color = color) { Text(message.text); Hint(at) }
            }
        }
    }
}
