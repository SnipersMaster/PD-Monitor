package app.pdmonitor.core

import kotlin.test.assertEquals
import kotlin.test.assertFailsWith
import kotlin.test.Test

class ValuesTest {
    @Test
    fun `values get the same stored form as on the server`() {
        assertEquals("", normalise("integer", "  "))
        assertEquals("2000", normalise("integer", "2,000"))
        assertEquals("2000", normalise("integer", "٢٬٠٠٠"))
        assertEquals("71.5", normalise("decimal", "٧١٫٥٠"))
        assertEquals("-150", normalise("signed", "−150"))
        assertEquals("0", normalise("signed", "-0"))
        assertEquals("100", normalise("integer", "100.0"))
        assertEquals("07:30", normalise("time", "7.30"))
        assertEquals("90", normalise("duration", "1:30"))
        assertEquals("90", normalise("duration", "90"))
        assertEquals("2026-12-05", normalise("date", "5/12/2026"))
        assertEquals("2026-12-05", normalise("date", "2026-12-05"))
    }

    @Test
    fun `mistakes are named`() {
        fun mistake(type: String, text: String) =
            assertFailsWith<MistakeException> { normalise(type, text) }.mistake
        assertEquals(Mistake.NUMBER, mistake("integer", "12a"))
        assertEquals(Mistake.NUMBER, mistake("integer", "1,5"))
        assertEquals(Mistake.WHOLE_NUMBER, mistake("integer", "1.5"))
        assertEquals(Mistake.NEGATIVE, mistake("decimal", "-1"))
        assertEquals(Mistake.TIME, mistake("time", "25:00"))
        assertEquals(Mistake.DATE, mistake("date", "31/02/2026"))
        assertEquals(Mistake.DURATION, mistake("duration", "1:75"))
        assertEquals(Mistake.TOO_LONG, mistake("text", "x".repeat(201)))
    }

    @Test
    fun `durations and dates are shown as people write them`() {
        assertEquals("1:05", shown("duration", "65"))
        assertEquals("65", shown("integer", "65"))
        assertEquals("05/12/2026", shown("date", "2026-12-05"))
        assertEquals("", shown("date", ""))
    }

    @Test
    fun `the server address may be typed without https`() {
        assertEquals("https://example.com", serverUrl(" example.com/ ").toString())
        assertEquals("http://10.0.2.2:8000", serverUrl("http://10.0.2.2:8000").toString())
        assertEquals(null, serverUrl("not an address"))
        assertEquals(null, serverUrl(""))
    }
}
