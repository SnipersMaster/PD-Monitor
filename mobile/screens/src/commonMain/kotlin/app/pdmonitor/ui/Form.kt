package app.pdmonitor.ui

import androidx.compose.foundation.BorderStroke
import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.relocation.BringIntoViewRequester
import androidx.compose.foundation.relocation.bringIntoViewRequester
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateMapOf
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.semantics.heading
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.text.input.KeyboardType
import androidx.compose.ui.unit.dp
import app.pdmonitor.core.Field
import app.pdmonitor.core.Missing
import app.pdmonitor.core.Place
import app.pdmonitor.core.Problem
import app.pdmonitor.core.ReadingForm
import app.pdmonitor.core.Reason
import app.pdmonitor.core.shown
import kotlinx.datetime.DatePeriod
import kotlinx.datetime.minus

/** The form on a page: its values, and whether the page already points at what is missing. */
class FormState(start: ReadingForm) {
    var form by mutableStateOf(start)
    var strict by mutableStateOf(false)
        private set

    /** What the server missed although this app did not, for example under newer rules. */
    val fromServer = mutableStateMapOf<Place, Problem>()
    internal var goTo by mutableStateOf<Place?>(null)

    fun change(next: ReadingForm, place: Place) {
        form = next
        fromServer.remove(place)
    }

    /** True when the values may be sent. Otherwise the page marks the problems and moves to the first. */
    fun check(): Boolean {
        val problems = form.problems(today())
        strict = true
        goTo = null
        goTo = order().firstOrNull { it in problems }
        return problems.isEmpty()
    }

    /** The page pointed at problems, and none is left. */
    val solved get() = strict && fromServer.isEmpty() && form.problems(today()).isEmpty()

    fun refuse(missing: List<Missing>) {
        missing.forEach { fromServer[Place(it.key, it.number)] = Problem(ReadingForm.reason(it)) }
        goTo = order().firstOrNull { it in fromServer }
    }

    fun problem(place: Place, all: Map<Place, Problem>): Problem? = fromServer[place]
        ?: all[place]?.takeIf { strict || it.reason in listOf(Reason.UNSURE, Reason.UNREADABLE, Reason.PHOTOS_DISAGREE) }

    private fun order() = form.mainFields.map { Place(it.key) } +
        form.parts.flatMap { part -> form.numbers(part).flatMap { n -> form.groupFields(part).map { Place(it.key, n) } } } +
        form.extraFields.map { Place(it.key) }
}

/** Fields that every form shows at once. The others are one tap away, and open when they hold a value. */
private fun Field.isUsual() = required || type == "date" || kind == "measurement" ||
    key in listOf("capd_fill_time", "capd_drain_time", "capd_appearance", "apd_start", "apd_end", "apd_cycles", "apd_alarms", "apd_appearance") || part == "cycle"

@Composable
fun FormBoxes(state: FormState, canRemove: (String, Int) -> Boolean = { _, _ -> true }, remove: (String, Int) -> Unit) {
    val form = state.form
    val problems = remember(form) { form.problems(today()) }
    Block { Boxes(state, form.mainFields, 0, problems) }
    form.parts.forEach { part ->
        form.numbers(part).forEach { number ->
            Block {
                Row(verticalAlignment = Alignment.CenterVertically) {
                    Text(T.part(part)(number), Modifier.weight(1f).semantics { heading() }, style = MaterialTheme.typography.titleMedium)
                    if (canRemove(part, number) && (part != "exchange" || form.numbers(part).size > 1)) {
                        PlainButton(T.remove(), danger = true) { remove(part, number) }
                    }
                }
                Boxes(state, form.groupFields(part), number, problems)
            }
        }
        if (form.canAdd(part)) SecondButton(T.addPart(part)()) { state.form = form.addGroup(part) }
    }
    if (form.extraFields.isNotEmpty()) {
        val filled = form.extraFields.any { form.entry(Place(it.key)).text.isNotEmpty() }
        var open by rememberSaveable { mutableStateOf(false) }
        if (open || filled) Block {
            Text(T.measurement(), Modifier.semantics { heading() }, style = MaterialTheme.typography.titleMedium)
            Boxes(state, form.extraFields, 0, problems)
        } else SecondButton(T.measurement()) { open = true }
    }
}

@Composable
private fun Boxes(state: FormState, fields: List<Field>, number: Int, problems: Map<Place, Problem>) {
    var more by rememberSaveable { mutableStateOf(false) }
    val hidden = fields.filter { field ->
        val place = Place(field.key, number)
        !field.isUsual() && state.form.entry(place).let { it.text.isEmpty() && it.flag.isEmpty() } && state.problem(place, problems) == null
    }
    fields.filter { more || it !in hidden }.forEach { ValueBox(state, it, Place(it.key, number), problems) }
    if (hidden.isNotEmpty()) PlainButton(if (more) T.fewerBoxes() else T.moreBoxes()) { more = !more }
}

@Composable
private fun ValueBox(state: FormState, field: Field, place: Place, problems: Map<Place, Problem>) {
    val entry = state.form.entry(place)
    val problem = state.problem(place, problems)
    val requester = remember { BringIntoViewRequester() }
    LaunchedEffect(state.goTo) {
        if (state.goTo == place) {
            requester.bringIntoView()
            state.goTo = null
        }
    }
    fun type(text: String) = state.change(state.form.type(place, text), place)

    val shape = RoundedCornerShape(12.dp)
    Column(
        Modifier.fillMaxWidth().bringIntoViewRequester(requester)
            .then(if (problem != null) Modifier.background(WarnPale, shape).border(BorderStroke(2.dp, Warn), shape).padding(10.dp) else Modifier),
        verticalArrangement = Arrangement.spacedBy(6.dp),
    ) {
        if (problem != null) Text(T.problem((problem.mistake ?: problem.reason).toString())(), color = Warn, style = MaterialTheme.typography.labelLarge)
        when (field.type) {
            "choice" -> ChoiceBox(field, entry.text, ::type)
            "date" -> {
                TextBox(field.words(), entry.text, ::type, hint = T.dateFormat(), latin = true, wrong = problem != null)
                val day = today()
                Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                    SecondButton(T.today(), modifier = Modifier.weight(1f)) { type(shown("date", day.toString())) }
                    SecondButton(T.yesterday(), modifier = Modifier.weight(1f)) { type(shown("date", day.minus(DatePeriod(days = 1)).toString())) }
                }
            }
            "time" -> TextBox(field.words(), entry.text, { type(withColon(entry.text, it)) }, hint = T.timeFormat(), latin = true,
                keyboard = KeyboardType.Decimal, wrong = problem != null)
            "duration" -> TextBox(field.words(), entry.text, ::type, hint = T.durationFormat(), latin = true, wrong = problem != null)
            "text" -> TextBox(field.words(), entry.text, ::type, wrong = problem != null)
            else -> {
                val label = field.words() + if (field.unit.isEmpty()) "" else " (${field.unit})"
                val minus = T.minus()
                TextBox(label, entry.text, ::type, latin = true, keyboard = KeyboardType.Decimal, wrong = problem != null,
                    // Number keyboards on iPhones have no minus sign.
                    trailing = if (field.type != "signed") null else ({
                        TextButton({ type(if (entry.text.startsWith("-")) entry.text.drop(1) else "-${entry.text}") },
                            Modifier.semantics { contentDescription = minus }) { Text("+/−") }
                    }))
            }
        }
        val isDay = place.key == ReadingForm.DATE_FIELD[state.form.kind] // a reading always needs its day
        if (problem != null && problem.reason !in listOf(Reason.INVALID, Reason.FUTURE, Reason.NO_READING) && !(isDay && entry.text.isBlank())) {
            SecondButton(if (entry.text.isBlank()) T.unknown() else T.right()) { state.change(state.form.agree(place), place) }
        }
    }
}

/** "0730" becomes "07:30" while typing, because number keyboards have no colon. */
internal fun withColon(before: String, now: String) =
    if (now.length > before.length && now.length == 4 && now.all { it.isDigit() }) "${now.take(2)}:${now.drop(2)}" else now

@Composable
private fun ChoiceBox(field: Field, value: String, choose: (String) -> Unit) {
    val arabic = LocalArabic.current
    var open by rememberSaveable { mutableStateOf(false) }
    if (open) Choice(field.words(), listOf("" to T.notChosen()) + field.choices.map { it.first() to field.choiceLabel(it.first(), arabic).orEmpty() }, value) {
        choose(it)
        open = false
    } else Row(verticalAlignment = Alignment.CenterVertically) {
        Column(Modifier.weight(1f)) {
            Hint(field.words())
            Text(field.choiceLabel(value, arabic) ?: T.notChosen())
        }
        PlainButton(T.change()) { open = true }
    }
}
