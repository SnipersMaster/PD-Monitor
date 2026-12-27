package app.pdmonitor.ui

import androidx.compose.foundation.BorderStroke
import androidx.compose.foundation.background
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.ColumnScope
import androidx.compose.foundation.layout.PaddingValues
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.layout.imePadding
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.widthIn
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.selection.toggleable
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.AlertDialog
import androidx.compose.material3.Button
import androidx.compose.material3.Card
import androidx.compose.material3.CardDefaults
import androidx.compose.material3.Checkbox
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.HorizontalDivider
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Shapes
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.material3.Typography
import androidx.compose.material3.lightColorScheme
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableIntStateOf
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.runtime.staticCompositionLocalOf
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.SolidColor
import androidx.compose.ui.graphics.vector.ImageVector
import androidx.compose.ui.graphics.vector.PathParser
import androidx.compose.ui.semantics.LiveRegionMode
import androidx.compose.ui.semantics.Role
import androidx.compose.ui.semantics.heading
import androidx.compose.ui.semantics.liveRegion
import androidx.compose.ui.semantics.role
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.text.TextStyle
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.input.KeyboardType
import androidx.compose.ui.text.input.PasswordVisualTransformation
import androidx.compose.ui.text.input.VisualTransformation
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.text.style.TextDirection
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import kotlin.time.Instant
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.launch
import kotlinx.datetime.LocalDate
import kotlinx.datetime.TimeZoneContext
import kotlinx.datetime.toLocalDateTime

val LocalModel = staticCompositionLocalOf<AppModel> { error("No model") }

// The same colours as the web pages (static/web/style.css).
val Ink = Color(0xFF1B2430)
val Soft = Color(0xFF55616F)
val Line = Color(0xFFD5DAE1)
val Page = Color(0xFFF3F4F6)
val Main = Color(0xFF1F4E79)
val MainPale = Color(0xFFE1EBF5)
val Warn = Color(0xFF7A4200)
val WarnPale = Color(0xFFFDF1DD)
val Good = Color(0xFF1D5C3A)
val GoodPale = Color(0xFFE3F2E9)
val Bad = Color(0xFF9B1C1C)
val BadPale = Color(0xFFFBE6E6)

@Composable
fun AppTheme(arabic: Boolean, content: @Composable () -> Unit) {
    // Every text starts on the side of the language on screen; a doctor's Latin name in an Arabic page too.
    fun text(size: Int, weight: FontWeight) = TextStyle(
        fontSize = size.sp, lineHeight = (size * 1.4).sp, fontWeight = weight,
        textDirection = TextDirection.Content, textAlign = if (arabic) TextAlign.Right else TextAlign.Left,
    )
    MaterialTheme(colorScheme = colors, typography = typography(::text), shapes = shapes, content = content)
}

private val colors = lightColorScheme(
    primary = Main, onPrimary = Color.White, primaryContainer = MainPale, onPrimaryContainer = Main,
    secondaryContainer = MainPale, onSecondaryContainer = Main, background = Page, onBackground = Ink,
    surface = Color.White, onSurface = Ink, onSurfaceVariant = Soft, surfaceContainer = Color.White,
    surfaceContainerHigh = Color.White, outline = Color(0xFF7C8794), outlineVariant = Line, error = Bad,
)

// Larger than usual: many patients are older, and some see badly because of diabetes.
private fun typography(text: (Int, FontWeight) -> TextStyle) = Typography(
    headlineMedium = text(26, FontWeight.Bold), titleLarge = text(21, FontWeight.Bold), titleMedium = text(18, FontWeight.SemiBold),
    bodyLarge = text(18, FontWeight.Normal), bodyMedium = text(16, FontWeight.Normal), bodySmall = text(15, FontWeight.Normal),
    labelLarge = text(18, FontWeight.SemiBold), labelMedium = text(15, FontWeight.Medium), labelSmall = text(14, FontWeight.Medium),
)

private val shapes = Shapes(small = RoundedCornerShape(10.dp), medium = RoundedCornerShape(16.dp), large = RoundedCornerShape(20.dp))

// ---- Icons ----

private fun icon(path: String, mirrored: Boolean = false) = ImageVector.Builder("", 24.dp, 24.dp, 24f, 24f, autoMirror = mirrored)
    .addPath(PathParser().parsePathString(path).toNodes(), fill = SolidColor(Color.Black)).build()

object Icons {
    val back = icon("M20 11H7.83l5.59-5.59L12 4l-8 8 8 8 1.41-1.41L7.83 13H20z", mirrored = true)
    val next = icon("M10 6 8.59 7.41 13.17 12l-4.58 4.59L10 18l6-6z", mirrored = true)
    val home = icon("M12 3 2 12h3v8h5v-6h4v6h5v-8h3z")
    val list = icon("M4 5h16v2H4zM4 11h16v2H4zM4 17h16v2H4z")
    val people = icon("M9 12a4 4 0 1 0 0-8 4 4 0 0 0 0 8zM1 20v-2c0-2.7 5.3-4 8-4s8 1.3 8 4v2zM16 12a4 4 0 0 0 0-8c-.4 0-.9.1-1.300.2a6 6 0 0 1 0 7.600c.4.100.900.200 1.300.200zM19 20h4v-2c0-1.900-2.600-3.100-5-3.700 1.200 1 1 2 1 3.700z")
    val settings = icon("M3 6h10v2H3zM17 6h4v2h-4zM13 4h2v6h-2zM3 16h4v2H3zM11 16h10v2H11zM7 14h2v6H7z")
    val bell = icon("M12 22a2 2 0 0 0 2-2h-4a2 2 0 0 0 2 2zM18 16v-5c0-3.100-1.600-5.600-4.500-6.300V4a1.500 1.500 0 0 0-3 0v.700C7.600 5.400 6 7.900 6 11v5l-2 2v1h16v-1z")
    val camera = icon("M9 3 7.200 5H4a2 2 0 0 0-2 2v12a2 2 0 0 0 2 2h16a2 2 0 0 0 2-2V7a2 2 0 0 0-2-2h-3.200L15 3zM12 18a5 5 0 1 1 0-10 5 5 0 0 1 0 10zM12 16a3 3 0 1 0 0-6 3 3 0 0 0 0 6z")
    val done = icon("M9 16.200 4.800 12l-1.400 1.400L9 19 21 7l-1.400-1.400z")
}

// ---- Building blocks ----

/** A page with a title and, unless it is the first one, a way back. */
@Composable
fun PageFrame(
    title: String,
    back: (() -> Unit)? = null,
    actions: @Composable () -> Unit = {},
    top: @Composable () -> Unit = {},
    bottom: (@Composable () -> Unit)? = null,
    content: @Composable ColumnScope.() -> Unit,
) = Column(Modifier.fillMaxSize().imePadding()) {
    if (back != null) SystemBack(action = back)
    Row(Modifier.fillMaxWidth().padding(horizontal = 8.dp).heightIn(min = 60.dp), verticalAlignment = Alignment.CenterVertically) {
        if (back != null) IconButton(back, Modifier.size(52.dp)) { Icon(Icons.back, T.back()) }
        Text(title, Modifier.weight(1f).padding(horizontal = 8.dp).semantics { heading() }, style = MaterialTheme.typography.titleLarge)
        actions()
    }
    top()
    Column(
        Modifier.weight(1f).fillMaxWidth().verticalScroll(rememberScrollState()),
        horizontalAlignment = Alignment.CenterHorizontally,
    ) {
        Column(
            Modifier.widthIn(max = 640.dp).fillMaxWidth().padding(start = 16.dp, end = 16.dp, top = 4.dp, bottom = 28.dp),
            verticalArrangement = Arrangement.spacedBy(14.dp), content = content,
        )
    }
    if (bottom != null) {
        HorizontalDivider(color = Line)
        Column(Modifier.fillMaxWidth().padding(horizontal = 16.dp, vertical = 10.dp), horizontalAlignment = Alignment.CenterHorizontally) {
            Column(Modifier.widthIn(max = 640.dp).fillMaxWidth(), verticalArrangement = Arrangement.spacedBy(8.dp)) { bottom() }
        }
    }
}

@Composable
fun Block(modifier: Modifier = Modifier, color: Color = Color.White, content: @Composable ColumnScope.() -> Unit) = Card(
    modifier.fillMaxWidth(), colors = CardDefaults.cardColors(containerColor = color, contentColor = Ink),
    border = if (color == Color.White) BorderStroke(1.dp, Line) else null,
) { Column(Modifier.padding(16.dp), verticalArrangement = Arrangement.spacedBy(10.dp), content = content) }

/** A card that opens something. */
@Composable
fun OpenCard(title: String, text: String?, color: Color = Color.White, open: () -> Unit) = Card(
    open, Modifier.fillMaxWidth(), colors = CardDefaults.cardColors(containerColor = color, contentColor = Ink),
    border = if (color == Color.White) BorderStroke(1.dp, Line) else null,
) {
    Row(Modifier.padding(16.dp).heightIn(min = 40.dp), verticalAlignment = Alignment.CenterVertically) {
        Column(Modifier.weight(1f), verticalArrangement = Arrangement.spacedBy(2.dp)) {
            Text(title, style = MaterialTheme.typography.titleMedium)
            if (text != null) Text(text, color = if (color == WarnPale) Warn else Soft, style = MaterialTheme.typography.bodyMedium)
        }
        Icon(Icons.next, null, tint = Soft)
    }
}

@Composable
fun Heading(text: String) =
    Text(text, Modifier.padding(top = 8.dp).semantics { heading() }, style = MaterialTheme.typography.titleMedium)

@Composable
fun Hint(text: String, color: Color = Soft) = Text(text, color = color, style = MaterialTheme.typography.bodyMedium)

@Composable
fun BigButton(text: String, enabled: Boolean = true, busy: Boolean = false, icon: ImageVector? = null, action: () -> Unit) = Button(
    action, Modifier.fillMaxWidth().heightIn(min = 56.dp), enabled = enabled && !busy, shape = RoundedCornerShape(14.dp),
    contentPadding = PaddingValues(horizontal = 16.dp, vertical = 10.dp),
) {
    if (busy) CircularProgressIndicator(Modifier.size(22.dp).padding(end = 2.dp), strokeWidth = 2.5.dp)
    else if (icon != null) Icon(icon, null, Modifier.size(24.dp))
    Text(text, Modifier.padding(horizontal = 8.dp))
}

@Composable
fun SecondButton(text: String, enabled: Boolean = true, danger: Boolean = false, modifier: Modifier = Modifier.fillMaxWidth(), action: () -> Unit) =
    OutlinedButton(
        action, modifier.heightIn(min = 52.dp), enabled = enabled, shape = RoundedCornerShape(14.dp),
        contentPadding = PaddingValues(horizontal = 14.dp, vertical = 8.dp),
        border = BorderStroke(1.5.dp, if (!enabled) Line else if (danger) Bad else Main),
        colors = androidx.compose.material3.ButtonDefaults.outlinedButtonColors(contentColor = if (danger) Bad else Main),
    ) { Text(text) }

@Composable
fun PlainButton(text: String, enabled: Boolean = true, danger: Boolean = false, action: () -> Unit) =
    TextButton(action, Modifier.heightIn(min = 48.dp), enabled = enabled) { Text(text, color = if (danger) Bad else Main) }

/** A message that a screen reader speaks as soon as it appears. */
@Composable
fun Notice(text: String, color: Color = Bad, back: Color = BadPale) = Text(
    text,
    Modifier.fillMaxWidth().background(back, RoundedCornerShape(12.dp)).padding(14.dp).semantics { liveRegion = LiveRegionMode.Polite },
    color = color,
)

@Composable
fun Tag(text: String, color: Color = Main, back: Color = MainPale) = Text(
    text, Modifier.background(back, RoundedCornerShape(50)).padding(horizontal = 12.dp, vertical = 3.dp),
    color = color, style = MaterialTheme.typography.labelMedium,
)

@Composable
fun Tick(text: String, on: Boolean, change: (Boolean) -> Unit) = Row(
    Modifier.fillMaxWidth().heightIn(min = 52.dp).toggleable(on, role = Role.Checkbox, onValueChange = change),
    verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(8.dp),
) {
    Checkbox(on, null, Modifier.padding(6.dp))
    Text(text, style = MaterialTheme.typography.bodyMedium)
}

@Composable
fun TextBox(
    label: String, text: String, change: (String) -> Unit, modifier: Modifier = Modifier, hint: String? = null,
    keyboard: KeyboardType = KeyboardType.Text, latin: Boolean = false, lines: Int = 1, wrong: Boolean = false,
    trailing: (@Composable () -> Unit)? = null, shown: VisualTransformation = VisualTransformation.None,
) = OutlinedTextField(
    text, change, modifier.fillMaxWidth(), label = { Text(label) }, supportingText = hint?.let { { Text(it, style = MaterialTheme.typography.bodySmall) } },
    keyboardOptions = KeyboardOptions(keyboardType = keyboard, autoCorrectEnabled = if (latin) false else null),
    // Numbers and addresses run left to right, on Arabic screens too.
    textStyle = MaterialTheme.typography.bodyLarge.copy(textDirection = if (latin) TextDirection.Ltr else TextDirection.Content),
    singleLine = lines == 1, minLines = lines, isError = wrong, trailingIcon = trailing, visualTransformation = shown,
    shape = RoundedCornerShape(12.dp),
)

@Composable
fun PasswordBox(label: String, text: String, hint: String? = null, change: (String) -> Unit) = Column {
    var visible by remember { mutableStateOf(false) }
    TextBox(label, text, change, hint = hint, keyboard = KeyboardType.Password, latin = true,
        shown = if (visible) VisualTransformation.None else PasswordVisualTransformation())
    Tick(T.showPassword(), visible) { visible = it }
}

/** Choose one of a few; all of them are visible. */
@Composable
fun <V> Choice(label: String, options: List<Pair<V, String>>, chosen: V?, choose: (V) -> Unit) = Column(verticalArrangement = Arrangement.spacedBy(8.dp)) {
    Text(label, color = Soft, style = MaterialTheme.typography.bodyMedium)
    for ((value, text) in options) {
        val on = value == chosen
        Surface(
            selected = on, onClick = { choose(value) }, modifier = Modifier.fillMaxWidth().semantics { this.role = Role.RadioButton }, shape = RoundedCornerShape(12.dp),
            color = if (on) MainPale else Color.White, border = BorderStroke(if (on) 2.dp else 1.dp, if (on) Main else Line),
        ) {
            Row(Modifier.padding(horizontal = 14.dp).heightIn(min = 52.dp), verticalAlignment = Alignment.CenterVertically) {
                Text(text, Modifier.weight(1f).padding(vertical = 8.dp), color = if (on) Main else Ink, fontWeight = if (on) FontWeight.SemiBold else null)
                if (on) Icon(Icons.done, null, tint = Main)
            }
        }
    }
}

@Composable
fun Ask(text: String, yes: String, no: String = T.cancel(), danger: Boolean = true, close: () -> Unit, action: () -> Unit) = AlertDialog(
    onDismissRequest = close, text = { Text(text, style = MaterialTheme.typography.bodyLarge) },
    confirmButton = { PlainButton(yes, danger = danger) { close(); action() } },
    dismissButton = { PlainButton(no, action = close) },
)

@Composable
fun Waiting(text: String = T.loading()) = Column(
    Modifier.fillMaxWidth().padding(vertical = 48.dp), Arrangement.spacedBy(16.dp), Alignment.CenterHorizontally,
) {
    CircularProgressIndicator()
    Text(text, Modifier.semantics { liveRegion = LiveRegionMode.Polite })
}

// ---- Calls to the server ----

/** Runs one call at a time for a page, and holds what went wrong. */
class Action(private val model: AppModel, private val scope: CoroutineScope) {
    var busy by mutableStateOf(false)
        private set
    var error by mutableStateOf<String?>(null)

    fun run(work: suspend () -> Unit) {
        if (busy) return
        busy = true
        error = null
        scope.launch {
            try {
                work()
            } catch (stopped: CancellationException) {
                throw stopped
            } catch (problem: Exception) {
                error = model.message(problem)
            } finally {
                busy = false
            }
        }
    }
}

@Composable
fun rememberAction(): Action {
    val model = LocalModel.current
    val scope = androidx.compose.runtime.rememberCoroutineScope()
    return remember { Action(model, scope) }
}

@Composable
fun Action.Error() = error?.let { Notice(it) } ?: Unit

/** Loads something, shows it, and lets the page load it again. */
@Composable
fun <V : Any> Load(vararg keys: Any?, failed: @Composable () -> Unit = {}, load: suspend () -> V, content: @Composable (V, again: () -> Unit) -> Unit) {
    val model = LocalModel.current
    var round by remember { mutableIntStateOf(0) }
    var value by remember(*keys) { mutableStateOf<V?>(null) }
    var error by remember(*keys) { mutableStateOf<String?>(null) }
    LaunchedEffect(round, *keys) {
        try {
            value = load()
            error = null
        } catch (stopped: CancellationException) {
            throw stopped
        } catch (problem: Exception) {
            error = model.message(problem)
        }
    }
    error?.let {
        Notice(it)
        SecondButton(T.tryAgain()) { error = null; round++ }
        if (value == null) failed()
    }
    value?.let { content(it) { round++ } } ?: if (error == null) Waiting() else Unit
}

// ---- Dates ----

fun LocalDate.words(arabic: Boolean) = "$day ${T.month(month.ordinal, arabic)} $year"

/** A date or a moment from the server, as people write it. */
@Composable
fun date(text: String, withTime: Boolean = false): String {
    val arabic = LocalArabic.current
    return remember(text, arabic, withTime) {
        LocalDate.parseOrNull(text)?.words(arabic) ?: Instant.parseOrNull(text)?.toLocalDateTime(TimeZoneContext.System.currentTimeZone())?.let {
            val clock = "${it.hour.toString().padStart(2, '0')}:${it.minute.toString().padStart(2, '0')}"
            it.date.words(arabic) + if (withTime) ", $clock".replace(",", if (arabic) "،" else ",") else ""
        } ?: text
    }
}

private fun LocalDate.Companion.parseOrNull(text: String) = try { parse(text) } catch (_: IllegalArgumentException) { null }

@Composable
fun rememberText(start: String = "") = rememberSaveable { mutableStateOf(start) }
