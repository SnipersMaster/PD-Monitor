package app.pdmonitor.core

import kotlinx.datetime.LocalDate

/** One box of the form: a field, and which exchange, cycle or bag it belongs to (0 for the main part). */
data class Place(val key: String, val number: Int = 0)

data class Entry(
    val text: String = "",
    /** The person typed this value, or looked at it and agreed. */
    val checked: Boolean = false,
    /** Why the photo reader wants a second look; empty when it does not. */
    val flag: String = "",
    /** What the server has now; null when it has nothing for this box. */
    val stored: String? = null,
    val storedChecked: Boolean = false,
)

enum class Reason { REQUIRED, FUTURE, NO_READING, UNSURE, UNREADABLE, PHOTOS_DISAGREE, INVALID }

data class Problem(val reason: Reason, val mistake: Mistake? = null)

/**
 * The values of one submission while a person types or checks them. It never fills in or confirms anything by itself.
 * The rules for what is missing follow `find_problems` in `records/services.py`; the server has the last word.
 */
data class ReadingForm(
    val kind: String,
    val fields: List<Field>,
    val entries: Map<Place, Entry> = emptyMap(),
    /** The numbers in use for each repeating part, such as exchange 1, 2 and 3. */
    val groups: Map<String, List<Int>> = emptyMap(),
) {
    private val byKey = fields.associateBy { it.key }

    val mainFields get() = fields.filter { it.kind == kind && it.part == "main" }

    /** Blood pressure, weight and temperature, which may come along with a treatment. */
    val extraFields get() = if (kind == "measurement") emptyList() else fields.filter { it.kind == "measurement" && it.type != "date" }

    val parts get() = listOf("cycle", "exchange", "bag").filter { part -> fields.any { it.kind == kind && it.part == part } }

    fun groupFields(part: String) = fields.filter { it.kind == kind && it.part == part }

    fun numbers(part: String) = groups[part].orEmpty()

    fun entry(place: Place) = entries[place] ?: Entry()

    fun type(place: Place, text: String) =
        copy(entries = entries + (place to entry(place).copy(text = text, checked = true)))

    /** "This is right", or "I do not know" when the box is empty. */
    fun agree(place: Place) = copy(entries = entries + (place to entry(place).copy(checked = true)))

    fun canAdd(part: String) = (numbers(part).lastOrNull() ?: 0) < MAX_GROUPS

    fun addGroup(part: String) = copy(groups = groups + (part to numbers(part) + ((numbers(part).lastOrNull() ?: 0) + 1)))

    fun removeGroup(part: String, number: Int): ReadingForm {
        val keys = groupFields(part).map { it.key }.toSet()
        val left = numbers(part) - number
        return copy(
            entries = entries.filterKeys { it.number != number || it.key !in keys },
            groups = groups + (part to if (left.isEmpty() && part == "exchange") listOf(1) else left),
        )
    }

    val isEmpty get() = entries.all { (place, entry) -> entry.text.isBlank() || place.key == DATE_FIELD[kind] }

    private fun valueOrNull(place: Place): String? = try {
        normalise(byKey.getValue(place.key).type, entry(place).text)
    } catch (_: MistakeException) {
        null
    }

    /** Everything that stops these values from being sent. */
    fun problems(today: LocalDate): Map<Place, Problem> {
        val found = mutableMapOf<Place, Problem>()
        for ((place, entry) in entries) {
            val field = byKey[place.key] ?: continue
            try {
                normalise(field.type, entry.text)
                if (entry.flag.isNotEmpty() && !entry.checked) found[place] = Problem(flagReason(entry.flag))
            } catch (error: MistakeException) {
                found[place] = Problem(Reason.INVALID, error.mistake)
            }
        }
        val datePlace = Place(DATE_FIELD.getValue(kind))
        val day = valueOrNull(datePlace)
        if (day == "") found[datePlace] = Problem(Reason.REQUIRED)
        else if (day != null && LocalDate.parse(day) > today) found[datePlace] = Problem(Reason.FUTURE)

        for (field in fields.filter { it.required && it.kind == kind && it.key != datePlace.key }) {
            for (number in if (field.part == "main") listOf(0) else numbersInUse(field.part)) {
                val place = Place(field.key, number)
                if (place !in found && entry(place).text.isBlank() && !entry(place).checked) found[place] = Problem(Reason.REQUIRED)
            }
        }
        val anyReading = entries.any { (place, entry) ->
            entry.text.isNotBlank() && byKey[place.key]?.type.let { it != "date" && it != "time" }
        }
        if (kind == "measurement" && !anyReading) found.getOrPut(Place("bp_systolic")) { Problem(Reason.NO_READING) }
        return found
    }

    /** Groups with something in them; a CAPD day needs at least one exchange. */
    private fun numbersInUse(part: String): List<Int> {
        val keys = groupFields(part).map { it.key }
        val used = numbers(part).filter { number -> keys.any { entry(Place(it, number)).let { e -> e.text.isNotBlank() || e.stored != null } } }
        return used.ifEmpty { if (part == "exchange") listOf(numbers(part).firstOrNull() ?: 1) else emptyList() }
    }

    /** What the server does not have yet, without the values that cannot be used. */
    fun changes(): List<ValueItem> = entries.mapNotNull { (place, entry) ->
        val field = byKey[place.key] ?: return@mapNotNull null
        val value = try {
            normalise(field.type, entry.text)
        } catch (_: MistakeException) {
            return@mapNotNull null
        }
        when {
            value != entry.stored.orEmpty() -> ValueItem(place.key, place.number, value, true)
            !entry.checked || (entry.stored != null && entry.storedChecked) -> null
            entry.stored != null && entry.flag.isEmpty() -> null
            else -> ValueItem(place.key, place.number, value, true) // looked at, or "I do not know"
        }
    }

    /** The boxes as typed, for keeping an unfinished form on the phone. */
    fun draft(): List<ValueItem> = entries.filterValues { it.text.isNotEmpty() || it.checked }
        .map { (place, entry) -> ValueItem(place.key, place.number, entry.text, entry.checked) }

    companion object {
        val DATE_FIELD = mapOf("apd" to "apd_date", "capd" to "capd_date", "measurement" to "measured_on")

        fun of(submission: Submission, fields: List<Field>): ReadingForm {
            val types = fields.associate { it.key to it.type }
            val entries = submission.observations.filter { it.key in types }.associate {
                Place(it.key, it.number) to
                    Entry(shown(types.getValue(it.key), it.value), it.checked, it.flag, it.value, it.checked)
            }
            return withGroups(submission.kind, fields, entries)
        }

        fun of(kind: String, fields: List<Field>, draft: List<ValueItem>): ReadingForm =
            withGroups(kind, fields, draft.associate { item ->
                val type = fields.firstOrNull { it.key == item.key }?.type.orEmpty()
                Place(item.key, item.number) to Entry(shown(type, item.value.orEmpty()), item.checked == true)
            })

        private fun withGroups(kind: String, fields: List<Field>, entries: Map<Place, Entry>): ReadingForm {
            val parts = fields.associate { it.key to it.part }
            val groups = entries.keys.filter { it.number > 0 }.groupBy({ parts[it.key].orEmpty() }, { it.number })
                .mapValues { (_, numbers) -> numbers.distinct().sorted() }
            val first = if (kind == "capd" && "exchange" !in groups) mapOf("exchange" to listOf(1)) else emptyMap()
            return ReadingForm(kind, fields, entries, groups + first)
        }

        private fun flagReason(flag: String) = when (flag) {
            "unreadable" -> Reason.UNREADABLE
            "photos_disagree" -> Reason.PHOTOS_DISAGREE
            else -> Reason.UNSURE
        }

        /** The same words as the server uses in `missing`. */
        fun reason(missing: Missing) = when (missing.reason) {
            "in_the_future" -> Reason.FUTURE
            "no_reading" -> Reason.NO_READING
            "not_checked" -> Reason.UNSURE
            else -> Reason.REQUIRED
        }
    }
}
