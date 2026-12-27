package app.pdmonitor.ui

import androidx.compose.foundation.Canvas
import androidx.compose.foundation.gestures.detectHorizontalDragGestures
import androidx.compose.foundation.gestures.detectTapGestures
import androidx.compose.foundation.horizontalScroll
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.rememberScrollState
import androidx.compose.material3.FilterChip
import androidx.compose.material3.HorizontalDivider
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableIntStateOf
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.geometry.CornerRadius
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.geometry.Rect
import androidx.compose.ui.geometry.RoundRect
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.Path
import androidx.compose.ui.graphics.StrokeCap
import androidx.compose.ui.graphics.StrokeJoin
import androidx.compose.ui.graphics.drawscope.DrawScope
import androidx.compose.ui.graphics.drawscope.Stroke
import androidx.compose.ui.input.pointer.pointerInput
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.text.TextMeasurer
import androidx.compose.ui.text.TextStyle
import androidx.compose.ui.text.drawText
import androidx.compose.ui.text.rememberTextMeasurer
import androidx.compose.ui.text.style.TextDirection
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import app.pdmonitor.core.Trends
import kotlin.math.abs
import kotlin.math.floor
import kotlin.math.log10
import kotlin.math.pow
import kotlin.math.round
import kotlin.math.roundToLong
import kotlin.time.Instant
import kotlinx.datetime.DateTimeUnit
import kotlinx.datetime.LocalDate
import kotlinx.datetime.TimeZoneContext
import kotlinx.datetime.atStartOfDayIn
import kotlinx.datetime.minus
import kotlinx.datetime.toLocalDateTime

/** Charts of confirmed values, the same ones as on the web page. */
@Composable
fun TrendsPage(patient: Long) {
    val model = LocalModel.current
    val navigator = LocalNavigator.current
    var days by rememberSaveable { mutableIntStateOf(30) }
    PageFrame(T.trends(), navigator::back) {
        Chips(listOf(30 to T.days30(), 90 to T.days90(), 365 to T.year(), 0 to T.wholePeriod()), days) { days = it }
        Load(days, load = {
            model.api.trends(patient, if (days == 0) null else today().minus(days - 1, DateTimeUnit.DAY).toString())
        }) { trends, _ ->
            Charts(trends)
            Hint(T.trendsHint())
        }
    }
}

@Composable
private fun Charts(trends: Trends) {
    Measure(T.fluidEachDay(), "mL", Shape.BARS, trends.ultrafiltration.map { Point(it.date, it.ml.toDouble()) })
    Measure(T.bloodPressure(), "mmHg", Shape.RANGES, trends.bloodPressure.map { Point(it.at, it.diastolic.toDouble(), it.systolic.toDouble()) }, T.pressureHint())
    Measure(T.weight(), "kg", Shape.LINE, trends.weight.map { Point(it.at, it.value) })
    Measure(T.temperature(), "°C", Shape.LINE, trends.temperature.map { Point(it.at, it.value) })
}

/** A few choices next to each other, for filters. */
@Composable
fun <V> Chips(options: List<Pair<V, String>>, chosen: V, choose: (V) -> Unit) =
    Row(Modifier.fillMaxWidth().horizontalScroll(rememberScrollState()), Arrangement.spacedBy(8.dp)) {
        options.forEach { (value, text) ->
            FilterChip(value == chosen, { choose(value) }, { Text(text, style = MaterialTheme.typography.labelMedium) }, Modifier.heightIn(min = 44.dp))
        }
    }

private enum class Shape { BARS, LINE, RANGES }

/** [value] is the lower one when there are two. */
private data class Point(val at: String, val value: Double, val top: Double? = null) {
    val moment: Long = try {
        LocalDate.parse(at).atStartOfDayIn(TimeZoneContext.System.currentTimeZone())
    } catch (_: IllegalArgumentException) {
        Instant.parse(at)
    }.toEpochMilliseconds()
    val words get() = listOfNotNull(top, value).joinToString("/") { number(it) }
}

@Composable
private fun Measure(title: String, unit: String, shape: Shape, points: List<Point>, hint: String? = null) = Block {
    Text(title, style = MaterialTheme.typography.titleMedium)
    if (points.isEmpty()) {
        Hint(T.noValues())
        return@Block
    }
    var chosen by remember(points) { mutableIntStateOf(points.lastIndex) }
    var list by rememberSaveable { mutableStateOf(false) }
    // The number and its unit stay together and in this order in Arabic too.
    fun words(point: Point) = "\u2066${point.words} $unit\u2069"

    val now = points[chosen]
    Text(words(now), style = MaterialTheme.typography.titleLarge)
    Hint(date(now.at, withTime = true))
    Chart(points, shape, chosen, title) { chosen = it }
    hint?.let { Hint(it) }
    PlainButton(if (list) T.hideList() else T.showList()) { list = !list }
    if (list) points.asReversed().forEachIndexed { index, point ->
        if (index > 0) HorizontalDivider(color = Line)
        Row(Modifier.fillMaxWidth(), Arrangement.spacedBy(12.dp)) {
            Text(date(point.at, withTime = true), Modifier.weight(1.3f), color = Soft, style = MaterialTheme.typography.bodyMedium)
            Text(words(point), Modifier.weight(1f), style = MaterialTheme.typography.bodyMedium)
        }
    }
}

/** Time runs from left to right in both languages, as on the web page. A finger on the chart chooses the nearest point. */
@Composable
private fun Chart(points: List<Point>, shape: Shape, chosen: Int, title: String, choose: (Int) -> Unit) {
    val measurer = rememberTextMeasurer()
    val arabic = LocalArabic.current
    val ticks = remember(points) { ticks(points.flatMap { listOfNotNull(it.value, it.top) }, shape == Shape.BARS) }
    val first = points.minOf { it.moment }
    val last = points.maxOf { it.moment }
    fun share(point: Point) = if (first == last) 0.5f else ((point.moment - first).toDouble() / (last - first)).toFloat()
    fun Plot.nearest(x: Float) = points.indices.minBy { abs(left + share(points[it]) * inner - x) }

    Canvas(
        Modifier.fillMaxWidth().height(190.dp).semantics { contentDescription = "$title: ${points[chosen].words}" }
            .pointerInput(points) { detectTapGestures { choose(Plot(size.width.toFloat(), density).nearest(it.x)) } }
            .pointerInput(points) { detectHorizontalDragGestures { change, _ -> choose(Plot(size.width.toFloat(), density).nearest(change.position.x)) } },
    ) {
        val place = Plot(size.width, density)
        val top = 10.dp.toPx()
        val bottom = size.height - 26.dp.toPx()
        fun x(point: Point) = place.left + share(point) * place.inner
        fun y(value: Double) = top + ((ticks.last() - value) / (ticks.last() - ticks.first()) * (bottom - top)).toFloat()

        for (tick in ticks) {
            drawLine(if (tick == 0.0) Soft else Line, Offset(place.edge, y(tick)), Offset(size.width, y(tick)), 1.dp.toPx())
            write(measurer, number(tick), y(tick)) { place.edge - 6.dp.toPx() - it }
        }
        val zone = TimeZoneContext.System.currentTimeZone()
        val moments = if (first == last) listOf(first) else listOf(first, first + (last - first) / 2, last)
        val names = moments.map { Instant.fromEpochMilliseconds(it).toLocalDateTime(zone).date }.map { "${it.day} ${T.month(it.month.ordinal, arabic)}" }
        // Two days make three equal places; each name is written once.
        names.forEachIndexed { index, name ->
            if (index > 0 && names[index - 1] == name) return@forEachIndexed
            val at = place.left + (if (moments.size == 1) 0.5f else index / 2f) * place.inner
            write(measurer, name, size.height - 9.dp.toPx()) { (at - it / 2).coerceIn(place.edge, size.width - it) }
        }

        val dot = 4.dp.toPx()
        val now = points[chosen]
        drawLine(Soft.copy(alpha = 0.5f), Offset(x(now), top), Offset(x(now), bottom), 1.dp.toPx())
        when (shape) {
            Shape.BARS -> {
                val width = (place.inner / points.size * 0.6f).coerceIn(3.dp.toPx(), 20.dp.toPx())
                points.forEachIndexed { index, point -> drawPath(bar(x(point), width, y(0.0), y(point.value), dot), if (index == chosen) Ink else Main) }
            }
            Shape.LINE -> {
                val line = Path().apply { points.forEachIndexed { index, point -> if (index == 0) moveTo(x(point), y(point.value)) else lineTo(x(point), y(point.value)) } }
                drawPath(line, Main, style = Stroke(2.dp.toPx(), cap = StrokeCap.Round, join = StrokeJoin.Round))
                // On a long period the dots would cover the line.
                if (points.size * 3 * dot < place.inner) points.forEach { drawCircle(Main, dot * 0.75f, Offset(x(it), y(it.value))) }
                mark(Offset(x(now), y(now.value)), Ink, dot)
            }
            Shape.RANGES -> points.forEachIndexed { index, point ->
                val color = if (index == chosen) Ink else Main
                val high = Offset(x(point), y(point.top ?: point.value))
                val low = Offset(x(point), y(point.value))
                val size = (place.inner / points.size / 3).coerceIn(1.5.dp.toPx(), dot)
                drawLine(color, high, low, (size / 2).coerceAtMost(2.dp.toPx()))
                drawCircle(color, size, high)
                drawCircle(Color.White, size, low)
                drawCircle(color, size, low, style = Stroke((size / 2).coerceAtMost(2.dp.toPx())))
            }
        }
    }
}

/** Where the drawing begins and ends, for drawing and for touching alike. */
private class Plot(width: Float, density: Float) {
    val edge = 46 * density
    val left = edge + 12 * density
    val inner = width - left - 12 * density
}

private fun DrawScope.mark(at: Offset, color: Color, size: Float) {
    drawCircle(Color.White, size + 2.dp.toPx(), at)
    drawCircle(color, size, at)
}

private fun DrawScope.write(measurer: TextMeasurer, text: String, middle: Float, left: (width: Float) -> Float) {
    val measured = measurer.measure(text, TextStyle(color = Soft, fontSize = 13.sp, textDirection = TextDirection.Content))
    drawText(measured, topLeft = Offset(left(measured.size.width.toFloat()), middle - measured.size.height / 2))
}

/** Rounded only at the end that carries the value. A measured zero is still seen: it is not a missing day. */
private fun bar(x: Float, width: Float, base: Float, end: Float, round: Float): Path {
    val radius = CornerRadius(minOf(round, width / 2, abs(base - end)))
    val rect = Rect(x - width / 2, minOf(base, end).let { if (base == end) it - 2 else it }, x + width / 2, maxOf(base, end))
    return Path().apply {
        addRoundRect(
            if (end <= base) RoundRect(rect, topLeft = radius, topRight = radius) else RoundRect(rect, bottomLeft = radius, bottomRight = radius),
        )
    }
}

/** Round numbers for the lines of a chart, from below the lowest value to above the highest. */
internal fun ticks(values: List<Double>, fromZero: Boolean): List<Double> {
    var low = values.min()
    var high = values.max()
    if (fromZero) { low = minOf(low, 0.0); high = maxOf(high, 0.0) }
    if (low == high) { low -= 1; high += 1 }
    val raw = (high - low) / 4
    val size = 10.0.pow(floor(log10(raw)))
    val step = listOf(1.0, 2.0, 2.5, 5.0, 10.0).map { it * size }.first { it >= raw * 0.999999 }
    var next = floor(low / step + 1e-9)
    return buildList {
        do { add(round(next * step * 1e6) / 1e6); next++ } while (last() < high - 1e-9)
    }
}

internal fun number(value: Double): String {
    val hundredths = (value * 100).roundToLong()
    val whole = "${if (hundredths < 0) "-" else ""}${abs(hundredths) / 100}"
    val rest = (abs(hundredths) % 100).toString().padStart(2, '0').trimEnd('0')
    return if (rest.isEmpty()) whole else "$whole.$rest"
}
