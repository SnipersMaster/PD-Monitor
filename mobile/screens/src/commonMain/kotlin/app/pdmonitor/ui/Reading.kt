package app.pdmonitor.ui

import androidx.compose.foundation.Image
import androidx.compose.foundation.background
import androidx.compose.foundation.clickable
import androidx.compose.foundation.gestures.detectTransformGestures
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.WindowInsets
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.ime
import androidx.compose.foundation.layout.padding
import androidx.compose.material3.HorizontalDivider
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableFloatStateOf
import androidx.compose.runtime.mutableIntStateOf
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clipToBounds
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.graphicsLayer
import androidx.compose.ui.input.pointer.pointerInput
import androidx.compose.ui.layout.ContentScale
import androidx.compose.ui.platform.LocalDensity
import androidx.compose.ui.unit.dp
import androidx.compose.ui.window.Dialog
import androidx.compose.ui.window.DialogProperties
import app.pdmonitor.core.ApiException
import app.pdmonitor.core.Field
import app.pdmonitor.core.MistakeException
import app.pdmonitor.core.Note
import app.pdmonitor.core.Photo
import app.pdmonitor.core.Place
import app.pdmonitor.core.ReadingForm
import app.pdmonitor.core.Status
import app.pdmonitor.core.Submission
import app.pdmonitor.core.Warning
import app.pdmonitor.core.normalise
import app.pdmonitor.core.shown
import kotlinx.coroutines.async
import kotlinx.coroutines.coroutineScope
import kotlinx.coroutines.delay

/** One submission, whatever state it is in. */
@Composable
fun ReadingPage(id: String) {
    val model = LocalModel.current
    val navigator = LocalNavigator.current
    var now by remember { mutableStateOf<Submission?>(null) }
    PageLoad(T.history(), navigator::back, {
        val fields = model.fields()
        now = model.api.submission(id)
        fields
    }) { fields ->
        val submission = now ?: return@PageLoad
        if (submission.status == Status.PROCESSING) LaunchedEffect(Unit) {
            while (now?.status == Status.PROCESSING) {
                delay(2000)
                try {
                    now = model.api.submission(id)
                } catch (error: Exception) {
                    if (error is kotlinx.coroutines.CancellationException) throw error // otherwise the next round tries again
                }
            }
        }
        when (submission.status) {
            Status.PROCESSING -> PageFrame(T.kind(submission.kind)(), navigator::back) {
                Waiting(T.readingPhoto())
                Hint(T.readingText())
            }
            Status.CHECK -> CheckPage(submission, fields)
            Status.PENDING -> UnfinishedPage(submission) { now = it }
            else -> SentPage(submission, fields) { now = it }
        }
    }
}

/** Correcting values after a doctor asked about them. */
@Composable
fun CorrectPage(id: String) {
    val model = LocalModel.current
    val navigator = LocalNavigator.current
    PageLoad(T.check(), navigator::back, { model.api.submission(id) to model.fields() }) { (submission, fields) -> CheckPage(submission, fields) }
}

/** Begun on another phone, or in the browser, and never finished there. */
@Composable
private fun UnfinishedPage(submission: Submission, changed: (Submission) -> Unit) {
    val model = LocalModel.current
    val navigator = LocalNavigator.current
    val action = rememberAction()
    PageFrame(T.kind(submission.kind)(), navigator::back) {
        Hint(T.stateDraft())
        action.Error()
        BigButton(T.check(), busy = action.busy) { action.run { changed(model.api.read(submission.id)) } }
        PlainButton(T.throwAway(), !action.busy, danger = true) { action.run { model.api.discard(submission.id); navigator.back() } }
    }
}

@Composable
private fun CheckPage(submission: Submission, fields: List<Field>) {
    val model = LocalModel.current
    val navigator = LocalNavigator.current
    val action = rememberAction()
    val state = remember { FormState(ReadingForm.of(submission, fields)) }
    val correcting = submission.status == Status.QUESTION
    var comment by rememberText(submission.comment)
    var savedComment by rememberText(submission.comment)
    var warnings by remember { mutableStateOf<List<Warning>?>(null) }
    var discarding by remember { mutableStateOf(false) }
    var leaving by remember { mutableStateOf(false) }
    val missing = T.someMissing()
    LaunchedEffect(state.form) { if (state.solved) action.error = null }

    suspend fun save() {
        val changes = state.form.changes()
        if (changes.isEmpty() && comment == savedComment) return
        val saved = model.api.saveValues(submission.id, changes, if (correcting) null else comment)
        savedComment = comment
        // Keep what cannot be saved yet, such as a half-typed number.
        val fresh = ReadingForm.of(saved, fields)
        val sent = changes.map { Place(it.key, it.number) }.toSet()
        state.form = state.form.copy(entries = state.form.entries.mapValues { (place, entry) -> if (place in sent) fresh.entry(place) else entry })
    }

    fun send(seen: Boolean) {
        if (!state.check()) {
            action.error = missing
            return
        }
        action.run {
            save()
            try {
                val sent = model.api.confirm(submission.id, seen)
                if (sent.status == Status.QUESTION) navigator.back() else navigator.replace(Screen.Result(Outcome.SENT))
            } catch (error: ApiException) {
                when (error.code) {
                    "look_again" -> warnings = error.warnings
                    "patient_must_confirm" -> navigator.replace(Screen.Result(Outcome.FOR_PATIENT))
                    "not_complete" -> { state.refuse(error.missing); throw error }
                    else -> throw error
                }
            }
        }
    }

    val back: () -> Unit = {
        when {
            state.form.changes().isEmpty() && comment == savedComment -> navigator.back()
            correcting -> leaving = true
            else -> action.run {
                try { save(); navigator.back() } catch (error: Exception) { leaving = true; throw error }
            }
        }
    }
    PageFrame(T.check(), back, top = { PhotoPane(submission.photos.filter { it.deletedAt == null }) }, bottom = {
        action.Error()
        BigButton(T.confirmSend(), busy = action.busy) { send(seen = false) }
    }) {
        val nothingRead = submission.photos.any { it.category != "other" } && submission.observations.isEmpty()
        when {
            correcting -> { submission.openQuestion?.let { Notice(it.question, Warn, WarnPale) }; Hint(T.correctedHint()) }
            nothingRead -> Notice(T.notRead(), Warn, WarnPale)
            submission.photos.isEmpty() -> Hint(T.typeHint())
            else -> Text(T.checkHint())
        }
        val known = remember { submission.observations.map { it.part to it.number }.toSet() }
        FormBoxes(state, canRemove = { part, number -> !correcting || part to number !in known }) { part, number ->
            if (part to number !in known) state.form = state.form.removeGroup(part, number)
            else action.run {
                model.api.removeGroup(submission.id, part, number)
                state.form = state.form.removeGroup(part, number)
            }
        }
        if (!correcting) {
            TextBox(T.comment(), comment, { if (it.length <= 1000) comment = it }, lines = 2)
            PlainButton(T.throwAway(), !action.busy, danger = true) { discarding = true }
        }
    }

    if (discarding) Ask(T.throwAwayAsk(), T.throwAway(), close = { discarding = false }) {
        action.run { model.api.discard(submission.id); navigator.back() }
    }
    if (leaving) Ask(if (correcting) T.leaveCorrections() else T.notSaved(), T.leave(), T.stay(), close = { leaving = false }) { navigator.back() }
    warnings?.let { list -> LookAgain(list, fields, { warnings = null }) { warnings = null; send(seen = true) } }
}

@Composable
private fun LookAgain(warnings: List<Warning>, fields: List<Field>, back: () -> Unit, send: () -> Unit) {
    val words = warnings.map { warning ->
        val label = fields.firstOrNull { it.key == warning.key }?.words().orEmpty() + if (warning.number > 0) " (${warning.number})" else ""
        when (warning.code) {
            "out_of_range" -> T.warning(warning.code)(label)
            "uf_mismatch" -> T.warning(warning.code)(label, warning.workedOut ?: "", warning.written ?: "")
            else -> T.warning(warning.code)()
        }
    }
    Ask(T.lookAgain() + "\n\n" + words.joinToString("\n") { "• $it" }, T.sendAsTheyAre(), T.goBack(), danger = false, close = back, action = send)
}

/** The photo stays in view above the values. A tap makes it large. */
@Composable
private fun PhotoPane(photos: List<Photo>, original: Boolean = false) {
    if (photos.isEmpty()) return
    val model = LocalModel.current
    var index by rememberSaveable { mutableIntStateOf(0) }
    var large by remember { mutableStateOf(false) }
    val photo = photos[index.coerceAtMost(photos.lastIndex)]
    val picture = rememberPicture(photo.id, if (original) 4000 else 2400) { model.api.photo(photo.id, original) }
    val typing = WindowInsets.ime.getBottom(LocalDensity.current) > 0
    val label = "${T.photo()} ${index + 1}/${photos.size}: ${T.category(photo.category)()}"
    Column(Modifier.fillMaxWidth().padding(horizontal = 16.dp).padding(bottom = 6.dp)) {
        PhotoView(picture, label, Modifier.fillMaxWidth().height(if (typing) 110.dp else 210.dp).clickable { large = true })
        if (photos.size > 1) Row(verticalAlignment = Alignment.CenterVertically) {
            Text(label, Modifier.weight(1f), style = MaterialTheme.typography.bodySmall)
            PlainButton("${(index + 1) % photos.size + 1}/${photos.size}") { index = (index + 1) % photos.size }
        }
    }
    val image = picture?.image
    if (large && image != null) Dialog({ large = false }, DialogProperties(usePlatformDefaultWidth = false)) {
        var scale by remember { mutableFloatStateOf(1f) }
        var offset by remember { mutableStateOf(Offset.Zero) }
        Box(Modifier.fillMaxSize().background(Color.Black).clipToBounds().pointerInput(Unit) {
            detectTransformGestures { _, pan, zoom, _ ->
                scale = (scale * zoom).coerceIn(1f, 6f)
                val limit = Offset(size.width * (scale - 1) / 2, size.height * (scale - 1) / 2)
                offset = (offset + pan).let { Offset(it.x.coerceIn(-limit.x, limit.x), it.y.coerceIn(-limit.y, limit.y)) }
            }
        }) {
            Image(image, label, Modifier.fillMaxSize().graphicsLayer { scaleX = scale; scaleY = scale; translationX = offset.x; translationY = offset.y }, contentScale = ContentScale.Fit)
            Box(Modifier.align(Alignment.BottomCenter).padding(24.dp).background(Color.White, MaterialTheme.shapes.medium)) {
                PlainButton(T.close()) { large = false }
            }
        }
    }
}

@Composable
private fun SentPage(submission: Submission, fields: List<Field>, changed: (Submission) -> Unit) {
    val model = LocalModel.current
    val navigator = LocalNavigator.current
    val arabic = LocalArabic.current
    PageFrame(T.kind(submission.kind)(), navigator::back, top = { PhotoPane(submission.photos.filter { it.deletedAt == null }) }) {
        Text(date(submission.date ?: submission.createdAt), style = MaterialTheme.typography.titleMedium)
        Tag(T.status(submission.status)(), if (submission.status == Status.QUESTION) Warn else Good, if (submission.status == Status.QUESTION) WarnPale else GoodPale)

        submission.openQuestion?.let { question ->
            val action = rememberAction()
            var answer by rememberText()
            Block(color = WarnPale) {
                Heading(T.question())
                Text(question.question)
                question.doctor?.let { Hint("${it.name}, ${date(question.askedAt)}") }
                TextBox(T.yourAnswer(), answer, { if (it.length <= 1000) answer = it }, lines = 3)
                action.Error()
                BigButton(T.sendAnswer(), answer.isNotBlank(), action.busy) { action.run { changed(model.api.answer(submission.id, answer.trim())) } }
                SecondButton(T.correctFirst(), !action.busy) { navigator.open(Screen.Correct(submission.id)) }
            }
        }

        Values(submission, fields)
        if (submission.comment.isNotEmpty()) Block { Hint(T.yourComment()); Text(submission.comment) }
        submission.clarifications.filter { it.answeredAt != null }.forEach { Block { Hint(T.question()); Text(it.question); Hint(T.yourAnswer()); Text(it.answer) } }
        submission.sentBy?.let { Hint(T.sentBy(it.name)) }
    }
}

/** The values as they were sent. [sources] adds what was read from the photo and what was typed, for doctors. */
@Composable
private fun Values(submission: Submission, fields: List<Field>, sources: Boolean = false) {
    val arabic = LocalArabic.current
    val types = fields.associateBy { it.key }
    val groups = submission.observations.filter { it.key in types }.groupBy { it.part to it.number }
    for ((group, values) in groups.toList().sortedWith(compareBy({ it.first.first != "main" }, { it.first.first }, { it.first.second }))) {
        Block {
            if (group.second > 0) Text(T.part(group.first)(group.second), style = MaterialTheme.typography.titleMedium)
            values.forEachIndexed { index, value ->
                if (index > 0) HorizontalDivider(color = Line)
                val field = types.getValue(value.key)
                @Composable fun words(text: String) = when {
                    text.isEmpty() -> T.unknownValue()
                    field.type == "choice" -> field.choiceLabel(text, arabic) ?: text
                    field.type == "duration" -> shown(field.type, text)
                    field.type == "date" -> date(text)
                    // The number and its unit stay together and in this order in Arabic too.
                    field.unit.isNotEmpty() -> "\u2066$text ${field.unit}\u2069"
                    else -> text
                }
                Row(Modifier.fillMaxWidth(), Arrangement.spacedBy(12.dp)) {
                    Text(field.words(), Modifier.weight(1f), color = Soft)
                    Column(Modifier.weight(1f)) {
                        Text(words(value.value))
                        value.corrections.lastOrNull()?.let { Hint(T.corrected(words(it.old))) }
                        val read = value.rawValue
                        if (sources && read != null && !sameValue(field, read, value.value) && read != value.corrections.lastOrNull()?.old)
                            Hint(T.readAs(if (read.isEmpty()) "–" else "\u2068$read\u2069"))
                        if (sources && value.source == "typed" && submission.photos.isNotEmpty()) Hint(T.typedByHand())
                    }
                }
            }
        }
    }
    submission.ufMl?.takeIf { submission.kind == "capd" }?.let { uf ->
        Block { Row(Modifier.fillMaxWidth(), Arrangement.spacedBy(12.dp)) {
            Text(if (uf < 0) T.fluidKept() else T.fluidRemoved(), Modifier.weight(1f))
            Text("\u2066${if (uf < 0) -uf else uf} mL\u2069", Modifier.weight(1f), style = MaterialTheme.typography.titleMedium)
        } }
    }
}

/** Whether the photo said the same in another way, such as 2.27% for 2.27. */
private fun sameValue(field: Field, read: String, value: String) = try {
    normalise(field.type, read.removeSuffix(field.unit)) == value
} catch (_: MistakeException) {
    false
}

@Composable
fun Fact(label: String, value: String) = Row(Modifier.fillMaxWidth(), Arrangement.spacedBy(12.dp)) {
    Text(label, Modifier.weight(1f), color = Soft)
    Text(value, Modifier.weight(1f))
}

private class ReviewData(val submission: Submission, val fields: List<Field>, val patient: String, val notes: List<Note>, val doctor: String)

/** One submission as a doctor sees it. */
@Composable
fun ReviewPage(id: String) {
    val model = LocalModel.current
    val navigator = LocalNavigator.current
    val action = rememberAction()
    var done by remember { mutableStateOf<Words?>(null) }
    var round by remember { mutableIntStateOf(0) }
    var data by remember { mutableStateOf<ReviewData?>(null) }
    PageLoad(T.history(), navigator::back, {
        loadReview(model, id).also { data = it }
    }) {
        val now = data ?: return@PageLoad
        val submission = now.submission
        val draft = submission.status in listOf(Status.PENDING, Status.PROCESSING, Status.CHECK)
        LaunchedEffect(round) { if (round > 0) action.run { data = loadReview(model, id) } }
        fun change(said: Words, call: suspend () -> Submission) = action.run {
            data = ReviewData(call(), now.fields, now.patient, now.notes, now.doctor)
            done = said
        }

        PageFrame(
            T.kind(submission.kind)(), navigator::back, top = { PhotoPane(submission.photos.filter { it.deletedAt == null }, original = true) },
            // What happened is said here, because the page may be scrolled.
            bottom = if (submission.status != Status.SUBMITTED && done == null && action.error == null) null else ({
                done?.let { Notice(it(), Good, GoodPale) }
                action.Error()
                if (submission.status == Status.SUBMITTED) BigButton(T.markReviewed(), busy = action.busy) { change(T.markedReviewed) { model.api.review(id) } }
            }),
        ) {
            OpenCard(now.patient, date(submission.date ?: submission.createdAt)) { navigator.open(Screen.Patient(submission.patient)) }
            val reviewed = submission.status == Status.REVIEWED
            Tag(T.doctorStatus(submission.status)(), if (reviewed) Good else Warn, if (reviewed) GoodPale else WarnPale)
            if (draft) Notice(T.notConfirmed(), Warn, WarnPale)
            submission.confirmedAt?.let { Hint(T.confirmedBy(submission.confirmedBy?.name.orEmpty(), date(it, withTime = true))) }
            submission.reviewedAt?.let { Hint(T.reviewedBy(submission.reviewedBy?.name.orEmpty(), date(it, withTime = true))) }
            if (submission.photos.any { it.deletedAt != null }) Hint(T.photoDeleted())

            Values(submission, now.fields, sources = true)
            if (submission.comment.isNotEmpty()) Block { Hint(T.yourComment()); Text(submission.comment) }

            if (submission.clarifications.isNotEmpty()) Heading(T.questions())
            submission.clarifications.forEach { asked ->
                Block {
                    Text(asked.question)
                    Hint("${asked.doctor?.name.orEmpty()}, ${date(asked.askedAt, withTime = true)}")
                    asked.answeredAt?.let { HorizontalDivider(color = Line); Text(asked.answer); Hint(date(it, withTime = true)) } ?: Hint(T.noAnswer())
                }
            }
            if (!draft && submission.status != Status.QUESTION) AskQuestion(action) { text -> change(T.questionSent) { model.api.ask(id, text) } }

            Heading(T.notes())
            Notes(submission.patient, id, now.notes, now.doctor) { round++ }
        }
    }
}

private suspend fun loadReview(model: AppModel, id: String) = coroutineScope {
    val fields = async { model.fields() }
    val people = async { model.api.relationships() }
    val doctor = async { model.api.doctorProfile() }
    val submission = model.api.submission(id)
    val notes = model.api.notes(submission.patient).filter { it.submission == id }
    val patient = people.await().firstOrNull { it.patient == submission.patient && it.status == "active" }?.patientName.orEmpty()
    ReviewData(submission, fields.await(), patient, notes, doctor.await().legalName)
}

@Composable
private fun AskQuestion(action: Action, send: (String) -> Unit) {
    var writing by rememberSaveable { mutableStateOf(false) }
    var question by rememberText()
    if (!writing) return SecondButton(T.askQuestion()) { writing = true }
    Block {
        TextBox(T.questionToPatient(), question, { if (it.length <= 1000) question = it }, lines = 3)
        Hint(T.questionHint())
        BigButton(T.sendQuestion(), question.isNotBlank(), action.busy) { send(question.trim()) }
        PlainButton(T.cancel(), !action.busy) { writing = false }
    }
}
