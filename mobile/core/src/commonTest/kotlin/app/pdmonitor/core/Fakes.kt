package app.pdmonitor.core

import io.ktor.client.engine.mock.MockEngine
import io.ktor.client.engine.mock.respond
import io.ktor.client.engine.mock.toByteArray
import io.ktor.http.Headers
import io.ktor.http.HttpHeaders
import io.ktor.http.HttpStatusCode
import io.ktor.http.headersOf
import kotlinx.io.IOException

class MemoryStore(override var tokens: Tokens? = null) : SessionStore

/** Turns every byte over, so that a test can see whether something was written in the clear. */
object FlipVault : Vault {
    override fun lock(plain: ByteArray) = ByteArray(plain.size) { plain[it].toInt().inv().toByte() }
    override fun open(locked: ByteArray) = lock(locked)
}

fun field(key: String, kind: String, part: String, type: String, required: Boolean = false) =
    Field(key, kind, part, type, key, key, required = required)

val FIELDS = listOf(
    field("capd_date", "capd", "main", "date", true),
    field("capd_fill_time", "capd", "exchange", "time"),
    field("capd_fill_volume", "capd", "exchange", "integer", true),
    field("capd_drain_volume", "capd", "exchange", "integer", true),
    field("apd_date", "apd", "main", "date", true),
    field("apd_duration", "apd", "main", "duration"),
    field("apd_uf_total", "apd", "main", "signed", true),
    field("cycle_uf", "apd", "cycle", "signed"),
    field("measured_on", "measurement", "main", "date", true),
    field("bp_systolic", "measurement", "main", "integer"),
    field("body_weight", "measurement", "main", "decimal"),
)

class Request(val method: String, val path: String, val headers: Headers, val body: String)

/** Stands in for the server: gives the next prepared answer, and remembers what it was asked. */
class FakeServer(private val answer: ((Request) -> Pair<Int, String>)? = null) {
    val requests = mutableListOf<Request>()
    val answers = ArrayDeque<Pair<Int, String>>()
    val store = MemoryStore(Tokens("old", "refresh-1"))
    val api = Api(store, { "https://example.com" }, { "ar" }, "Test") {
        MockEngine.create {
            addHandler { data ->
                val body = data.body.toByteArray().decodeToString()
                val request = Request(data.method.value, data.url.encodedPath.removePrefix("/api/v1/"), data.headers, body)
                requests += request
                val (code, text) = answer?.invoke(request) ?: answers.removeFirst()
                if (code == 0) throw IOException("No connection")
                respond(text, HttpStatusCode.fromValue(code), headersOf(HttpHeaders.Location, "https://elsewhere.example/"))
            }
        }
    }

    fun next(code: Int, text: String) = answers.add(code to text)
}
