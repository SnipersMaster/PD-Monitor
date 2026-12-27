package app.pdmonitor.core

import io.ktor.client.HttpClient
import io.ktor.client.engine.HttpClientEngine
import io.ktor.client.plugins.HttpTimeout
import io.ktor.client.request.forms.formData
import io.ktor.client.request.forms.MultiPartFormDataContent
import io.ktor.client.request.header
import io.ktor.client.request.request
import io.ktor.client.request.setBody
import io.ktor.client.statement.readRawBytes
import io.ktor.http.ContentType
import io.ktor.http.Headers
import io.ktor.http.HttpHeaders
import io.ktor.http.HttpMethod
import io.ktor.http.URLBuilder
import io.ktor.http.Url
import io.ktor.http.appendPathSegments
import io.ktor.http.content.OutgoingContent
import io.ktor.http.content.TextContent
import io.ktor.http.isSuccess
import io.ktor.http.parseUrl
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.IO
import kotlinx.coroutines.NonCancellable
import kotlinx.coroutines.sync.Mutex
import kotlinx.coroutines.sync.withLock
import kotlinx.coroutines.withContext
import kotlinx.io.IOException
import kotlinx.serialization.SerializationException
import kotlinx.serialization.builtins.ListSerializer
import kotlinx.serialization.json.Json
import kotlinx.serialization.json.JsonArray
import kotlinx.serialization.json.JsonElement
import kotlinx.serialization.json.JsonObject
import kotlinx.serialization.json.JsonPrimitive
import kotlinx.serialization.json.add
import kotlinx.serialization.json.buildJsonObject
import kotlinx.serialization.json.contentOrNull
import kotlinx.serialization.json.encodeToJsonElement
import kotlinx.serialization.json.put
import kotlinx.serialization.json.putJsonArray

/** The server could not be reached, or what answered was not the server. Trying again later may work. */
class UnreachableException(cause: Throwable? = null) : Exception("The server cannot be reached", cause)

/** The server refused. [code] is fixed and decides what the app does; [detail] is for the person, in their language. */
class ApiException(
    val status: Int,
    val code: String,
    val detail: String,
    val missing: List<Missing> = emptyList(),
    val warnings: List<Warning> = emptyList(),
) : Exception("$status $code")

/** Where the signed-in state is kept. Must be saved before the setter returns. */
interface SessionStore {
    var tokens: Tokens?
}

val AppJson = Json {
    ignoreUnknownKeys = true
    coerceInputValues = true
    explicitNulls = false
}

/**
 * The server's API for patients, caregivers and doctors (docs/api.md).
 * Calls throw [ApiException] when the server refuses, and [UnreachableException] when it cannot be reached.
 */
class Api internal constructor(
    private val store: SessionStore,
    private val server: () -> String,
    private val language: () -> String,
    private val device: String,
    engine: (once: Boolean) -> HttpClientEngine,
) {
    constructor(store: SessionStore, server: () -> String, language: () -> String, device: String) :
        this(store, server, language, device, ::httpEngine)

    private val client = client(engine(false))

    // A refresh token works once, and using it twice ends the session. So this client never repeats a request.
    private val refreshClient = client(engine(true))
    private val refreshing = Mutex()

    // ---- Account ----

    suspend fun register(registration: Registration) =
        nothing("POST", "account/register", AppJson.encodeToJsonElement(registration), signedIn = false)

    suspend fun resendCode(contact: String) =
        nothing("POST", "account/resend-code", fields("contact" to contact), signedIn = false)

    suspend fun verify(contact: String, password: String, code: String) =
        begin("account/verify", fields("contact" to contact, "password" to password, "code" to code, "device" to device))

    suspend fun signIn(contact: String, password: String, otp: String) =
        begin("account/sign-in", fields("contact" to contact, "password" to password, "otp" to otp, "device" to device))

    suspend fun requestReset(contact: String) =
        nothing("POST", "account/request-reset", fields("contact" to contact), signedIn = false)

    suspend fun reset(contact: String, code: String, password: String) =
        nothing("POST", "account/reset", fields("contact" to contact, "code" to code, "password" to password), false)

    suspend fun signOut() = nothing("POST", "account/sign-out")

    suspend fun signOutEverywhere() = nothing("DELETE", "me/sessions")

    suspend fun changePassword(old: String, new: String) =
        nothing("POST", "me/password", fields("old_password" to old, "new_password" to new))

    suspend fun closeAccount(password: String) = nothing("POST", "me/close", fields("password" to password))

    suspend fun me(): User = get("me")

    suspend fun updateMe(name: String? = null, language: String? = null, outsideMessages: Boolean? = null): User =
        call("PATCH", "me", buildJsonObject {
            name?.let { put("name", it) }
            language?.let { put("language", it) }
            outsideMessages?.let { put("outside_messages", it) }
        })

    suspend fun profile(): PatientProfile = get("me/patient")

    suspend fun updateProfile(profile: PatientProfile): PatientProfile = call("PATCH", "me/patient", fields(
        "name" to profile.name, "birth_date" to profile.birthDate,
        "treatment_type" to profile.treatmentType, "cycler_model" to profile.cyclerModel,
    ))

    suspend fun doctorProfile(): DoctorProfile = get("me/doctor")

    suspend fun updateDoctor(details: DoctorDetails): DoctorProfile =
        call("PATCH", "me/doctor", AppJson.encodeToJsonElement(details))

    /** The first document also asks for verification. */
    suspend fun addDocument(kind: String, picture: ByteArray) {
        send("POST", url("me/doctor/documents"), MultiPartFormDataContent(formData {
            append("kind", kind)
            append("file", picture, fileHeaders("document"))
        }))
    }

    // ---- Readings ----

    suspend fun fields(): List<Field> = get("fields")

    suspend fun submissions(page: Int = 1, status: String? = null, patient: Long? = null, kind: String? = null): Page<SubmissionSummary> =
        get("submissions", "page" to page.toString(), "status" to status, "patient" to patient?.toString(), "kind" to kind)

    suspend fun submission(id: String): Submission = get("submissions/$id")

    /** Begin a submission. The same [clientId] gives back the same one, so this can be repeated safely. */
    suspend fun start(clientId: String, kind: String, patient: Long?, comment: String): Submission =
        call("POST", "submissions", buildJsonObject {
            put("client_id", clientId)
            put("kind", kind)
            patient?.let { put("patient", it) }
            put("comment", comment)
        })

    suspend fun addPhoto(id: String, category: String, number: Int, photo: ByteArray): Photo {
        val body = MultiPartFormDataContent(formData {
            append("category", category)
            append("number", number.toString())
            append("photo", photo, fileHeaders("photo"))
        })
        return decode(send("POST", url("submissions/$id/photos"), body))
    }

    suspend fun read(id: String): Submission = call("POST", "submissions/$id/read")

    suspend fun saveValues(id: String, values: List<ValueItem>, comment: String? = null): Submission =
        call("PATCH", "submissions/$id/values", buildJsonObject {
            put("values", AppJson.encodeToJsonElement(values))
            comment?.let { put("comment", it) }
        })

    suspend fun removeGroup(id: String, part: String, number: Int): Submission =
        call("DELETE", "submissions/$id/values", null, "part" to part, "number" to number.toString())

    suspend fun confirm(id: String, warningsSeen: Boolean): Submission =
        call("POST", "submissions/$id/confirm", buildJsonObject { put("warnings_seen", warningsSeen) })

    suspend fun answer(id: String, text: String): Submission =
        call("POST", "submissions/$id/answer", fields("answer" to text))

    suspend fun discard(id: String) = nothing("DELETE", "submissions/$id")

    /** [original] gives the file as it was sent, for reading small digits. */
    suspend fun photo(id: String, original: Boolean = false): ByteArray =
        send("GET", url("photos/$id", "original" to if (original) "1" else null), null)

    // ---- A doctor's work ----

    suspend fun patients(page: Int = 1, search: String = ""): Page<PatientProfile> =
        get("patients", "page" to page.toString(), "search" to search.trim().ifEmpty { null })

    suspend fun patient(id: Long): PatientProfile = get("patients/$id")

    suspend fun trends(patient: Long, since: String?): Trends = get("patients/$patient/trends", "since" to since)

    suspend fun review(id: String): Submission = call("POST", "submissions/$id/review")

    suspend fun ask(id: String, question: String): Submission =
        call("POST", "submissions/$id/question", fields("question" to question))

    suspend fun addNote(patient: Long, text: String, shared: Boolean, submission: String?): Note =
        call("POST", "patients/$patient/notes", buildJsonObject {
            put("text", text)
            put("shared_with_patient", shared)
            submission?.let { put("submission", it) }
        })

    /** Only for the doctor's own notes. The earlier text is kept. */
    suspend fun changeNote(id: Long, text: String, shared: Boolean): Note =
        call("PUT", "notes/$id", buildJsonObject { put("text", text); put("shared_with_patient", shared) })

    suspend fun addPlan(patient: Long, treatment: String, startsOn: String, text: String): Plan =
        call("POST", "patients/$patient/plans", fields("treatment_type" to treatment, "starts_on" to startsOn, "text" to text))

    // ---- People and messages ----

    suspend fun relationships(): List<Relationship> = get("relationships")

    suspend fun approve(id: Long, mayConfirm: Boolean?): Relationship =
        call("POST", "relationships/$id/approve", buildJsonObject { mayConfirm?.let { put("may_confirm", it) } })

    suspend fun decline(id: Long): Relationship = call("POST", "relationships/$id/decline", buildJsonObject {})

    suspend fun endAccess(id: Long) = nothing("DELETE", "relationships/$id")

    suspend fun invitations(): List<Invitation> = get("invitations")

    suspend fun invite(role: String): Invitation = call("POST", "invitations", fields("role" to role))

    suspend fun cancelInvitation(id: Long) = nothing("DELETE", "invitations/$id")

    /** A doctor says for which [organization] they ask. */
    suspend fun useInvitation(code: String, organization: String = ""): Relationship =
        call("POST", "invitations/use", fields("code" to code, "organization" to organization))

    suspend fun messages(page: Int = 1, unread: Boolean = false): Page<Message> =
        get("notifications", "page" to page.toString(), "unread" to if (unread) "1" else null)

    suspend fun markRead(ids: List<Long>) =
        nothing("POST", "notifications/read", buildJsonObject { putJsonArray("ids") { ids.forEach { add(it) } } })

    suspend fun notes(patient: Long): List<Note> = get("patients/$patient/notes")

    suspend fun plans(patient: Long): List<Plan> = get("patients/$patient/plans")

    // ---- How calls are made ----

    private suspend fun begin(path: String, body: JsonObject): User = withContext(NonCancellable) {
        val answer: SignedIn = decode(send("POST", url(path), json(body), signedIn = false))
        store.tokens = Tokens(answer.access, answer.refresh)
        answer.user
    }

    private suspend inline fun <reified T> get(path: String, vararg query: Pair<String, String?>): T =
        call("GET", path, null, *query)

    private suspend inline fun <reified T> call(
        method: String, path: String, body: JsonElement? = null, vararg query: Pair<String, String?>,
    ): T = decode(send(method, url(path, *query), body?.let(::json)))

    private suspend fun nothing(method: String, path: String, body: JsonElement? = null, signedIn: Boolean = true) {
        send(method, url(path), body?.let(::json), signedIn)
    }

    private fun url(path: String, vararg query: Pair<String, String?>): Url {
        val base = serverUrl(server()) ?: throw UnreachableException()
        return URLBuilder(base).apply {
            appendPathSegments("api/v1/$path".split("/"))
            for ((name, value) in query) if (value != null) parameters.append(name, value)
        }.build()
    }

    private suspend fun send(method: String, url: Url, body: OutgoingContent?, signedIn: Boolean = true): ByteArray {
        val used = if (signedIn) store.tokens?.access ?: throw signedOut() else null
        try {
            return execute(client, method, url, body, used)
        } catch (error: ApiException) {
            if (used == null || error.status != 401) throw error
        }
        return execute(client, method, url, body, refresh(used))
    }

    /** New tokens in place of [stale]. One call at a time; the others then use the tokens that it brought. */
    private suspend fun refresh(stale: String): String = withContext(NonCancellable) {
        // Not cancellable: if the answer were dropped when a screen closes, the session would be lost.
        refreshing.withLock {
            val now = store.tokens ?: throw signedOut()
            if (now.access != stale) return@withLock now.access
            try {
                val answer = execute(refreshClient, "POST", url("account/refresh"), json(fields("refresh" to now.refresh)), null)
                val fresh: Tokens = decode(answer)
                store.tokens = fresh
                fresh.access
            } catch (error: ApiException) {
                if (error.status == 401) store.tokens = null
                throw error
            }
        }
    }

    private suspend fun execute(
        client: HttpClient, method: String, url: Url, body: OutgoingContent?, token: String?,
    ): ByteArray = withContext(Dispatchers.IO) {
        val (status, bytes) = try {
            val reply = client.request(url) {
                this.method = HttpMethod(method)
                header(HttpHeaders.AcceptLanguage, language())
                if (token != null) header(HttpHeaders.Authorization, "Bearer $token")
                if (body != null) setBody(body) else if (method == "POST") setBody(json(JsonObject(emptyMap())))
            }
            reply.status to reply.readRawBytes()
        } catch (error: IOException) {
            throw UnreachableException(error)
        }
        if (status.isSuccess()) bytes else throw problem(status.value, bytes)
    }

    private fun client(engine: HttpClientEngine) = HttpClient(engine) {
        followRedirects = false // the token goes to this server only
        expectSuccess = false
        install(HttpTimeout) {
            connectTimeoutMillis = 15_000
            socketTimeoutMillis = 60_000
            requestTimeoutMillis = 180_000 // a large photo on a slow connection
        }
    }

    private fun json(body: JsonElement) = TextContent(body.toString(), ContentType.Application.Json)

    private fun fields(vararg pairs: Pair<String, String>) =
        JsonObject(pairs.associate { (name, value) -> name to JsonPrimitive(value) })

    private fun fileHeaders(name: String) = Headers.build {
        append(HttpHeaders.ContentType, "application/octet-stream") // the server looks at the content itself
        append(HttpHeaders.ContentDisposition, "filename=\"$name\"")
    }

    private fun signedOut() = ApiException(401, "signed_out", "")

    private inline fun <reified T> decode(bytes: ByteArray): T = try {
        AppJson.decodeFromString<T>(bytes.decodeToString())
    } catch (error: SerializationException) {
        throw UnreachableException(error) // for example the sign-in page of a public Wi-Fi
    }
}

/** The address as typed, made usable: `https://` is added when nothing was given. Null when it is not an address. */
internal fun serverUrl(text: String): Url? {
    val typed = text.trim().trimEnd('/')
    if (typed.isEmpty() || typed.any { it.isWhitespace() }) return null
    return parseUrl(if ("://" in typed) typed else "https://$typed")?.takeIf { it.host.isNotEmpty() }
}

fun isServerAddress(text: String) = serverUrl(text) != null

/** The address of one of the server's web pages, for the browser. */
fun webPage(server: String, path: String): String? =
    serverUrl(server)?.let { URLBuilder(it).apply { appendPathSegments(path.split("/")) }.buildString() }

internal fun problem(status: Int, body: ByteArray): ApiException {
    val data = try {
        AppJson.parseToJsonElement(body.decodeToString()) as? JsonObject
    } catch (_: SerializationException) {
        null // a web page from something in between
    } ?: return ApiException(status, "http_$status", "")

    fun first(element: JsonElement?): String = when (element) {
        is JsonPrimitive -> element.contentOrNull.orEmpty()
        is JsonArray -> element.firstNotNullOfOrNull { first(it).ifEmpty { null } }.orEmpty()
        is JsonObject -> element.values.firstNotNullOfOrNull { first(it).ifEmpty { null } }.orEmpty()
        null -> ""
    }

    // A mistake in one field comes without `detail`, under the field's name.
    val detail = first(data["fields"]).ifEmpty { first(data["detail"]) }.ifEmpty { first(data) }
    return ApiException(
        status, first(data["code"]).ifEmpty { "invalid" }, detail,
        missing = data["missing"]?.let { AppJson.decodeFromJsonElement(ListSerializer(Missing.serializer()), it) }.orEmpty(),
        warnings = data["warnings"]?.let { AppJson.decodeFromJsonElement(ListSerializer(Warning.serializer()), it) }.orEmpty(),
    )
}
