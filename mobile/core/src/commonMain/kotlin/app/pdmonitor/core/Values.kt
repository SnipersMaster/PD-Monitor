package app.pdmonitor.core

import kotlinx.datetime.LocalDate

/** Why a typed value cannot be used. */
enum class Mistake { DATE, TIME, DURATION, NUMBER, WHOLE_NUMBER, NEGATIVE, TOO_LONG }

class MistakeException(val mistake: Mistake) : Exception(mistake.name)

private const val MAX_TEXT = 200
private const val DIGITS = "٠١٢٣٤٥٦٧٨٩۰۱۲۳۴۵۶۷۸۹"
private val DATE_ISO = Regex("""([0-9]{4})[-/. ]+([0-9]{1,2})[-/. ]+([0-9]{1,2})""")
private val DATE_DAY_FIRST = Regex("""([0-9]{1,2})[-/. ]+([0-9]{1,2})[-/. ]+([0-9]{4})""")
private val TIME = Regex("""([0-9]{1,2})[:.]([0-9]{2})(?::[0-9]{2})?""")
private val HOURS = Regex("""([0-9]{1,2}):([0-5][0-9])""")
private val MINUTES = Regex("[0-9]{1,4}")
private val THOUSANDS = Regex("""(?<=[0-9])[,٬](?=[0-9]{3}(?:[^0-9]|$))""")
private val NUMBER = Regex("""[+-]?[0-9]{1,6}(\.[0-9]{1,3})?""")

/** Arabic digits and signs turned into the ones that the server stores. */
fun western(text: String): String = buildString {
    for (char in text) {
        val digit = DIGITS.indexOf(char)
        append(
            when {
                digit >= 0 -> '0' + digit % 10
                char == '٫' -> '.'
                char == '−' || char == '–' -> '-'
                char == '\u200e' || char == '\u200f' || char == '\u061c' -> continue // marks for writing direction
                else -> char
            },
        )
    }
}.trim()

/**
 * The stored form of a value; "" stays "". Throws [MistakeException] when it cannot be used.
 * The same rules as `records/values.py`, so that mistakes show while typing. The server checks again.
 */
fun normalise(type: String, typed: String): String {
    val plain = typed.trim()
    if (plain.isEmpty()) return ""
    if (plain.length > MAX_TEXT) throw MistakeException(Mistake.TOO_LONG)
    if (type == "text" || type == "choice") return plain
    val text = western(plain)
    return when (type) {
        "date" -> date(text)
        "time" -> TIME.matchEntire(text)?.destructured?.let { (hour, minute) ->
            if (hour.toInt() > 23 || minute.toInt() > 59) null else "${hour.padStart(2, '0')}:$minute"
        } ?: throw MistakeException(Mistake.TIME)
        "duration" -> HOURS.matchEntire(text)?.destructured?.let { (hours, minutes) ->
            (hours.toInt() * 60 + minutes.toInt()).toString()
        } ?: MINUTES.matchEntire(text)?.value?.toInt()?.toString() ?: throw MistakeException(Mistake.DURATION)
        else -> number(type, text)
    }
}

private fun date(text: String): String {
    val parts = DATE_ISO.matchEntire(text)?.groupValues?.drop(1)
        ?: DATE_DAY_FIRST.matchEntire(text)?.groupValues?.drop(1)?.reversed() // day first, as in Oman
        ?: throw MistakeException(Mistake.DATE)
    val (year, month, day) = parts.map(String::toInt)
    return try {
        LocalDate(year, month, day).toString()
    } catch (_: IllegalArgumentException) {
        throw MistakeException(Mistake.DATE)
    }
}

private fun number(type: String, text: String): String {
    val plain = THOUSANDS.replace(text, "")
    if (!NUMBER.matches(plain)) throw MistakeException(Mistake.NUMBER)
    val whole = plain.trimStart('+', '-').substringBefore('.').trimStart('0').ifEmpty { "0" }
    val rest = plain.substringAfter('.', "").trimEnd('0')
    if (type != "decimal" && rest.isNotEmpty()) throw MistakeException(Mistake.WHOLE_NUMBER)
    val size = if (rest.isEmpty()) whole else "$whole.$rest"
    if (size == "0" || !plain.startsWith('-')) return size
    if (type != "signed") throw MistakeException(Mistake.NEGATIVE)
    return "-$size"
}

/** A stored value as people write it: 90 minutes as 1:30, and dates with the day first. */
fun shown(type: String, value: String): String = when (type) {
    "duration" -> value.toIntOrNull()?.let { "${it / 60}:${(it % 60).toString().padStart(2, '0')}" } ?: value
    "date" -> DATE_ISO.matchEntire(value)?.destructured?.let { (year, month, day) -> "$day/$month/$year" } ?: value
    else -> value
}
