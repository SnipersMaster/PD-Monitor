package app.pdmonitor.core

import kotlinx.datetime.LocalDate
import kotlin.test.assertEquals
import kotlin.test.assertFalse
import kotlin.test.assertTrue
import kotlin.test.Test

class ReadingFormTest {
    private val today = LocalDate(2026, 12, 26)
    private fun empty(kind: String) = ReadingForm.of(kind, FIELDS, emptyList())
    private fun read(vararg observations: Observation) =
        ReadingForm.of(Submission("s", 1, "capd", Status.CHECK, createdAt = "", observations = observations.toList()), FIELDS)

    @Test
    fun `an empty CAPD day asks for its date and one exchange`() {
        val problems = empty("capd").problems(today)
        assertEquals(
            setOf(Place("capd_date"), Place("capd_fill_volume", 1), Place("capd_drain_volume", 1)), problems.keys,
        )
        assertTrue(problems.values.all { it.reason == Reason.REQUIRED })
    }

    @Test
    fun `not knowing a value is accepted, but not for the date`() {
        val form = empty("capd").agree(Place("capd_date")).agree(Place("capd_fill_volume", 1))
            .type(Place("capd_drain_volume", 1), "2100")
        assertEquals(setOf(Place("capd_date")), form.problems(today).keys)
        assertTrue(ValueItem("capd_fill_volume", 1, "", true) in form.changes())
    }

    @Test
    fun `an exchange that was added but left empty is ignored`() {
        val form = empty("capd").type(Place("capd_date"), "2026-12-26").type(Place("capd_fill_volume", 1), "2000")
            .type(Place("capd_drain_volume", 1), "2100").addGroup("exchange")
        assertEquals(emptyMap<Place, Problem>(), form.problems(today))
        val started = form.type(Place("capd_fill_time", 2), "12:00")
        assertEquals(setOf(Place("capd_fill_volume", 2), Place("capd_drain_volume", 2)), started.problems(today).keys)
        assertEquals(form.entries, started.removeGroup("exchange", 2).entries)
    }

    @Test
    fun `dates in the future and measurements without a reading are refused`() {
        val form = empty("measurement").type(Place("measured_on"), "27/12/2026")
        assertEquals(Reason.FUTURE, form.problems(today)[Place("measured_on")]?.reason)
        assertEquals(Reason.NO_READING, form.problems(today)[Place("bp_systolic")]?.reason)
        assertFalse(Place("bp_systolic") in form.type(Place("body_weight"), "70").problems(today))
    }

    @Test
    fun `marked values need a look, and only changes are sent`() {
        val form = read(
            Observation("capd_date", "main", value = "2026-12-25"),
            Observation("capd_fill_volume", "exchange", 1, value = "2000", flag = "unsure"),
            Observation("capd_drain_volume", "exchange", 1, value = "", flag = "unreadable"),
        )
        assertEquals(Reason.UNSURE, form.problems(today)[Place("capd_fill_volume", 1)]?.reason)
        assertEquals(Reason.UNREADABLE, form.problems(today)[Place("capd_drain_volume", 1)]?.reason)
        assertEquals(emptyList<ValueItem>(), form.changes())

        val done = form.agree(Place("capd_fill_volume", 1)).type(Place("capd_drain_volume", 1), "٢١٠٠")
        assertEquals(emptyMap<Place, Problem>(), done.problems(today))
        assertEquals(
            listOf(ValueItem("capd_fill_volume", 1, "2000", true), ValueItem("capd_drain_volume", 1, "2100", true)),
            done.changes(),
        )
    }

    @Test
    fun `a duration that was not touched is not a change`() {
        val submission = Submission("s", 1, "apd", Status.CHECK, createdAt = "",
            observations = listOf(Observation("apd_duration", "main", value = "545")))
        val form = ReadingForm.of(submission, FIELDS)
        assertEquals("9:05", form.entry(Place("apd_duration")).text)
        assertEquals(emptyList<ValueItem>(), form.changes())
    }

    @Test
    fun `clearing a value is a change`() {
        val form = read(Observation("capd_fill_volume", "exchange", 1, value = "2000", checked = true))
            .type(Place("capd_fill_volume", 1), "")
        assertEquals(listOf(ValueItem("capd_fill_volume", 1, "", true)), form.changes())
    }

    @Test
    fun `a draft comes back as it was typed`() {
        val form = empty("apd").type(Place("apd_uf_total"), "12x").addGroup("cycle").type(Place("cycle_uf", 1), "-20")
            .agree(Place("apd_duration"))
        val back = ReadingForm.of("apd", FIELDS, form.draft())
        assertEquals(form.entries, back.entries)
        assertEquals(listOf(1), back.numbers("cycle"))
        assertEquals(Mistake.NUMBER, back.problems(today)[Place("apd_uf_total")]?.mistake)
    }
}
