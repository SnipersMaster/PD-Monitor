package app.pdmonitor.core

import kotlin.test.Test
import kotlin.test.assertEquals
import kotlin.test.assertFailsWith
import kotlin.test.assertNull
import kotlin.test.assertTrue
import kotlinx.coroutines.async
import kotlinx.coroutines.awaitAll
import kotlinx.coroutines.test.runTest

private const val SIGNED_OUT = """{"code": "signed_out", "detail": "Sign in again."}"""

class ApiTest {
    @Test
    fun `many calls with an old token cause one refresh`() = runTest {
        val server = FakeServer { request ->
            when {
                request.path == "account/refresh" -> 200 to """{"access": "new", "refresh": "refresh-2", "access_expires_at": "x"}"""
                request.headers["Authorization"] == "Bearer new" -> 200 to "[]"
                else -> 401 to SIGNED_OUT
            }
        }
        List(8) { async { server.api.relationships() } }.awaitAll()
        val refresh = server.requests.single { it.path == "account/refresh" }
        assertNull(refresh.headers["Authorization"])
        assertEquals("""{"refresh":"refresh-1"}""", refresh.body)
        assertEquals(Tokens("new", "refresh-2"), server.store.tokens)
    }

    @Test
    fun `a refused refresh signs out, a lost connection does not`() = runTest {
        val server = FakeServer()
        server.next(401, SIGNED_OUT)
        server.next(0, "")
        assertFailsWith<UnreachableException> { server.api.me() }
        assertEquals("refresh-1", server.store.tokens?.refresh)

        server.next(401, SIGNED_OUT)
        server.next(401, SIGNED_OUT)
        assertEquals("signed_out", assertFailsWith<ApiException> { server.api.me() }.code)
        assertNull(server.store.tokens)
    }

    @Test
    fun `refusals carry their code, words and values`() = runTest {
        val server = FakeServer()
        server.next(409, """{"code": "look_again", "detail": "Look", "warnings":
            [{"code": "uf_mismatch", "key": "capd_uf", "number": 2, "worked_out": 100, "written": 200}]}""")
        val look = assertFailsWith<ApiException> { server.api.confirm("1", false) }
        assertEquals("look_again", look.code)
        assertEquals(Warning("uf_mismatch", "capd_uf", 2, 100, 200), look.warnings.single())

        server.next(400, """{"patient": {"birth_date": ["Check this date."]}}""")
        assertEquals("Check this date.", assertFailsWith<ApiException> { server.api.requestReset("x") }.detail)

        server.next(400, """{"code": "bad_values", "detail": "Some", "fields": {"capd_uf:1": "This is not a number."}}""")
        val bad = assertFailsWith<ApiException> { server.api.saveValues("1", emptyList()) }
        assertEquals("This is not a number.", bad.detail)
        assertTrue(server.requests.all { it.headers["Accept-Language"] == "ar" })
    }

    @Test
    fun `an answer from something else is a connection problem`() = runTest {
        val server = FakeServer()
        server.next(200, "<html>Sign in to the hotel network</html>")
        assertFailsWith<UnreachableException> { server.api.me() }
        server.next(502, "<html>")
        assertEquals(502, assertFailsWith<ApiException> { server.api.me() }.status)
    }

    @Test
    fun `the token never follows a redirect`() = runTest {
        val server = FakeServer()
        server.next(302, "")
        assertEquals(302, assertFailsWith<ApiException> { server.api.me() }.status)
        assertEquals(1, server.requests.size)
    }
}
