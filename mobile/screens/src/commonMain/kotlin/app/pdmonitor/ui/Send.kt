package app.pdmonitor.ui

import androidx.compose.foundation.Image
import androidx.compose.foundation.background
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.widthIn
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.IconButton
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.collectAsState
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.produceState
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberUpdatedState
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.ImageBitmap
import androidx.compose.ui.layout.ContentScale
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.unit.dp
import app.pdmonitor.core.Delivery
import app.pdmonitor.core.MAX_GROUPS
import app.pdmonitor.core.MAX_PHOTOS
import app.pdmonitor.core.OutboxItem
import app.pdmonitor.core.OutboxState
import app.pdmonitor.core.ReadingForm
import app.pdmonitor.core.ValueItem
import app.pdmonitor.core.categoriesFor
import app.pdmonitor.core.newId
import kotlin.time.Clock
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.IO
import kotlinx.coroutines.async
import kotlinx.coroutines.delay
import kotlinx.coroutines.launch
import kotlinx.coroutines.withContext
import kotlinx.datetime.TimeZoneContext
import kotlinx.datetime.todayIn

fun today() = Clock.System.todayIn(TimeZoneContext.System.currentTimeZone())

/** First page of a new reading: photo or typing. Nothing is kept until there is something to keep. */
@Composable
fun NewPage(screen: Screen.New) {
    val model = LocalModel.current
    val navigator = LocalNavigator.current
    val id = rememberSaveable { newId() } // the same after Android stopped the app behind the camera
    val action = rememberAction()
    fun item(typed: Boolean) = OutboxItem(
        id, model.user!!.id, screen.kind, screen.patient, screen.patientName, typed, createdAt = Clock.System.now().toEpochMilliseconds(),
    )
    val photos = rememberAddPhotos(screen.kind, action, { id }) {
        if (model.outbox.find(id) == null) model.outbox.save(item(typed = false))
    }

    PageFrame(T.kind(screen.kind)(), navigator::back) {
        if (screen.patientName.isNotEmpty()) Tag(screen.patientName)
        Block {
            Text(T.howPhoto())
            action.Error()
            if (photos.hasCamera) BigButton(T.takePhoto(), busy = action.busy, icon = Icons.camera) { photos.take() }
            SecondButton(T.choosePhoto(), !action.busy) { photos.choose() }
        }
        Block {
            SecondButton(T.typeIn(), !action.busy) {
                action.run {
                    model.outbox.save(item(typed = true))
                    navigator.replace(Screen.Typing(id))
                }
            }
        }
        Hint(T.notWatched())
    }
    // Photos were added, by this page or before Android stopped the app.
    val items by model.outbox.items.collectAsState()
    LaunchedEffect(items) { if (items.any { it.id == id && it.photos.isNotEmpty() }) navigator.replace(Screen.Photos(id)) }
}

/** Camera and gallery, with the photos going straight into the encrypted outbox. */
@Composable
private fun rememberAddPhotos(kind: String, action: Action, item: () -> String, before: suspend () -> Unit = {}): PhotoSource {
    val model = LocalModel.current
    val failed = T.photoFailed()
    val notAllowed = T.noCamera()
    val answered by rememberUpdatedState { answer: PhotoAnswer ->
        when (answer) {
            PhotoAnswer.Failed -> action.error = failed
            PhotoAnswer.NotAllowed -> action.error = notAllowed
            is PhotoAnswer.Taken -> action.run {
                model.scope.async {
                    before()
                    for (photo in answer.photos) {
                        if ((model.outbox.find(item())?.photos?.size ?: MAX_PHOTOS) >= MAX_PHOTOS) break
                        model.outbox.addPhoto(item(), photo, categoriesFor(kind).first(), 1)
                    }
                }.await()
            }
        }
    }
    return rememberPhotoSource { answered(it) }
}

@Composable
fun PhotosPage(id: String) {
    val model = LocalModel.current
    val navigator = LocalNavigator.current
    val items by model.outbox.items.collectAsState()
    val item = items.firstOrNull { it.id == id }
    if (item == null) {
        LaunchedEffect(Unit) { navigator.back() }
        return
    }
    val action = rememberAction()
    val photos = rememberAddPhotos(item.kind, action, { id })
    var comment by rememberText(item.comment)
    var asking by remember { mutableStateOf(false) }
    fun change(edit: (OutboxItem) -> OutboxItem) { model.scope.launch { model.outbox.change(id, edit) } }

    PageFrame(T.kind(item.kind)(), { change { it.copy(comment = comment) }; navigator.back() }, bottom = {
        BigButton(T.sendPhotos(), item.photos.isNotEmpty(), action.busy) {
            action.run {
                model.outbox.change(id) { it.copy(comment = comment.trim(), state = OutboxState.WAITING) }
                navigator.replace(Screen.Sending(id))
            }
        }
    }) {
        if (item.patientName.isNotEmpty()) Tag(item.patientName)
        if (item.state == OutboxState.REFUSED) Notice(item.refusal.ifEmpty { T.failed() })
        item.photos.forEachIndexed { index, photo ->
            Block {
                val picture = rememberPicture(photo.file, 1000) { model.outbox.photo(id, photo.file) }
                PhotoView(picture, "${T.photo()} ${index + 1}")
                var choosing by rememberSaveable(photo.file) { mutableStateOf(false) }
                if (choosing) {
                    Choice(T.whatIsIt(), categoriesFor(item.kind).map { it to T.category(it)() }, photo.category) { chosen ->
                        change { all -> all.copy(photos = all.photos.map { if (it.file == photo.file) it.copy(category = chosen, number = 1) else it }) }
                        choosing = false
                    }
                } else {
                    Row(verticalAlignment = Alignment.CenterVertically) {
                        Text(T.category(photo.category)(), Modifier.weight(1f), style = MaterialTheme.typography.titleMedium)
                        PlainButton(T.change()) { choosing = true }
                    }
                }
                if (photo.category == "bag_label") {
                    Stepper(if (item.kind == "capd") T.exchangeNumber() else T.bagNumber(), photo.number) { number ->
                        change { all -> all.copy(photos = all.photos.map { if (it.file == photo.file) it.copy(number = number) else it }) }
                    }
                }
                PlainButton(T.remove(), danger = true) { model.scope.launch { model.outbox.removePhoto(id, photo.file) } }
            }
        }
        action.Error()
        if (item.photos.size < MAX_PHOTOS) {
            if (photos.hasCamera) SecondButton(T.anotherPhoto(), !action.busy) { photos.take() }
            SecondButton(T.choosePhoto(), !action.busy) { photos.choose() }
        }
        TextBox(T.comment(), comment, { if (it.length <= 1000) comment = it }, lines = 2)
        PlainButton(T.throwAway(), danger = true) { asking = true }
    }
    if (asking) Ask(T.throwAwayAsk(), T.throwAway(), close = { asking = false }) { model.scope.launch { model.outbox.remove(id) } }
}

@Composable
private fun Stepper(label: String, number: Int, change: (Int) -> Unit) = Row(
    Modifier.fillMaxWidth(), Arrangement.spacedBy(4.dp), Alignment.CenterVertically,
) {
    val less = T.less()
    val more = T.plus()
    Text(label, Modifier.weight(1f))
    IconButton({ change(number - 1) }, Modifier.size(52.dp).semantics { contentDescription = less }, enabled = number > 1) { Text("−", style = MaterialTheme.typography.titleLarge) }
    Text("$number", Modifier.widthIn(min = 28.dp), textAlign = TextAlign.Center, style = MaterialTheme.typography.titleMedium)
    IconButton({ change(number + 1) }, Modifier.size(52.dp).semantics { contentDescription = more }, enabled = number < MAX_GROUPS) { Text("+", style = MaterialTheme.typography.titleLarge) }
}

/** Typed readings. They are kept on the phone while typing and need no connection. */
@Composable
fun TypingPage(id: String) {
    val model = LocalModel.current
    val navigator = LocalNavigator.current
    val item = remember { model.outbox.find(id) }
    if (item == null) {
        LaunchedEffect(Unit) { navigator.back() }
        return
    }
    PageLoad(T.kind(item.kind)(), navigator::back, { model.fields() }) { fields ->
        val action = rememberAction()
        var asking by remember { mutableStateOf(false) }
        var comment by rememberText(item.comment)
        val page = remember {
            val start = item.values.ifEmpty {
                // Only the day, and only where it is plain. An APD treatment starts on the evening before.
                if (item.kind == "apd") emptyList() else listOf(ValueItem(ReadingForm.DATE_FIELD.getValue(item.kind), 0, today().toString(), true))
            }
            FormState(ReadingForm.of(item.kind, fields, start))
        }
        LaunchedEffect(page.form, comment) {
            delay(500)
            model.outbox.change(id) { if (it.state == OutboxState.WAITING) it else it.copy(values = page.form.draft(), comment = comment) }
        }
        val missing = T.someMissing()
        LaunchedEffect(page.form) { if (page.solved) action.error = null }
        PageFrame(T.kind(item.kind)(), {
            model.scope.launch {
                if (page.form.isEmpty && comment.isBlank()) model.outbox.remove(id)
                else model.outbox.change(id) { it.copy(values = page.form.draft(), comment = comment) }
            }
            navigator.back()
        }, bottom = {
            action.Error()
            BigButton(T.confirmSend(), busy = action.busy) {
                if (page.check()) action.run {
                    model.outbox.change(id) { it.copy(values = page.form.changes(), comment = comment.trim(), state = OutboxState.WAITING) }
                    navigator.replace(Screen.Sending(id))
                } else action.error = missing
            }
        }) {
            if (item.patientName.isNotEmpty()) Tag(item.patientName)
            if (item.state == OutboxState.REFUSED) Notice(item.refusal.ifEmpty { T.failed() })
            Hint(T.typeHint())
            FormBoxes(page) { part, number -> page.form = page.form.removeGroup(part, number) }
            TextBox(T.comment(), comment, { if (it.length <= 1000) comment = it }, lines = 2)
            PlainButton(T.throwAway(), danger = true) { asking = true }
        }
        if (asking) Ask(T.throwAwayAsk(), T.throwAway(), close = { asking = false }) {
            model.scope.launch { model.outbox.remove(id) }
            navigator.back()
        }
    }
}

/** A page whose content comes from the server; it has its title and way back from the start. */
@Composable
fun <V : Any> PageLoad(title: String, back: () -> Unit, load: suspend () -> V, content: @Composable (V) -> Unit) {
    val model = LocalModel.current
    var value by remember { mutableStateOf<V?>(null) }
    val action = rememberAction()
    LaunchedEffect(Unit) { action.run { value = load() } }
    value?.let { content(it) } ?: PageFrame(title, back) {
        if (action.error == null) Waiting() else {
            action.Error()
            SecondButton(T.tryAgain()) { action.run { value = load() } }
        }
        if (!model.signedIn.collectAsState().value) Hint(T.signInAgain())
    }
}

@Composable
fun SendingPage(id: String) {
    val model = LocalModel.current
    val navigator = LocalNavigator.current
    LaunchedEffect(id) {
        val owner = model.user?.id ?: return@LaunchedEffect
        // In the app's own scope: closing this page does not stop it.
        val result = try { model.scope.async { model.outbox.send(id, owner) }.await() } catch (_: IllegalStateException) { null }
        when (result) {
            is Delivery.Sent -> navigator.replace(Screen.Result(Outcome.SENT))
            is Delivery.ForPatient -> navigator.replace(Screen.Result(Outcome.FOR_PATIENT))
            is Delivery.Check -> navigator.replace(Screen.Reading(result.submission))
            Delivery.Later -> {
                model.platform.sendInBackground()
                navigator.replace(Screen.Result(Outcome.LATER))
            }
            is Delivery.Refused -> {
                val typed = model.outbox.find(id)?.typed == true
                navigator.replace(if (typed) Screen.Typing(id) else Screen.Photos(id))
            }
            Delivery.SignedOut -> Unit // the sign-in page comes up by itself
            null -> navigator.back()
        }
    }
    PageFrame(T.sending(), navigator::back) { Waiting(T.sending()) }
}

@Composable
fun ResultPage(outcome: Outcome) {
    val navigator = LocalNavigator.current
    val home = { navigator.tab(Screen.Home) }
    val (title, text) = when (outcome) {
        Outcome.SENT -> T.sentTitle to T.sentText
        Outcome.LATER -> T.laterTitle to T.laterText
        Outcome.FOR_PATIENT -> T.patientConfirms to T.patientConfirmsText
    }
    AskForNotifications()
    PageFrame(title(), home, bottom = { BigButton(T.done(), action = home) }) {
        Notice(text(), if (outcome == Outcome.SENT) Good else Main, if (outcome == Outcome.SENT) GoodPale else MainPale)
        Hint(T.notWatched())
    }
}

// ---- Photos on the screen ----

/** Null while it loads. */
class Picture(val image: ImageBitmap?)

@Composable
fun rememberPicture(key: String, side: Int, load: suspend () -> ByteArray): Picture? = produceState<Picture?>(null, key) {
    value = try {
        val bytes = load()
        Picture(withContext(Dispatchers.IO) { decodePhoto(bytes, side) })
    } catch (error: Exception) {
        if (error is kotlinx.coroutines.CancellationException) throw error
        Picture(null)
    }
}.value

@Composable
fun PhotoView(picture: Picture?, label: String, modifier: Modifier = Modifier.fillMaxWidth().height(200.dp)) {
    val shape = RoundedCornerShape(12.dp)
    when {
        picture == null -> androidx.compose.foundation.layout.Box(modifier.background(Line, shape))
        picture.image == null -> Hint(T.photoFailed())
        else -> Image(picture.image, label, modifier.clip(shape).background(Color.Black), contentScale = ContentScale.Fit)
    }
}
