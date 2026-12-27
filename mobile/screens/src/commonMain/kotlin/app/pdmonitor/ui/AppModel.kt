package app.pdmonitor.ui

import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.setValue
import app.pdmonitor.core.Api
import app.pdmonitor.core.ApiException
import app.pdmonitor.core.AppJson
import app.pdmonitor.core.Field
import app.pdmonitor.core.Message
import app.pdmonitor.core.Outbox
import app.pdmonitor.core.OutboxState
import app.pdmonitor.core.SessionStore
import app.pdmonitor.core.Tokens
import app.pdmonitor.core.UnreachableException
import app.pdmonitor.core.User
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.SupervisorJob
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.serialization.KSerializer
import kotlinx.serialization.Serializable
import kotlinx.serialization.builtins.ListSerializer
import okio.FileSystem
import okio.SYSTEM

/** What the home page needs to begin a reading without a connection. */
@Serializable
data class Known(val treatment: String? = null, val patients: List<KnownPatient> = emptyList())

@Serializable
data class KnownPatient(val id: Long, val name: String)

/** What the app knows and keeps while it runs. One for the whole process; background work uses it too. */
class AppModel(val platform: Platform) {
    private val files = FileSystem.SYSTEM

    init {
        files.createDirectories(platform.folder)
    }

    /** For work that must finish although its screen closes. */
    val scope = CoroutineScope(SupervisorJob() + Dispatchers.Main)

    var arabic by mutableStateOf(readText("language")?.let { it == "ar" } ?: platform.arabic)
        private set

    var server by mutableStateOf(readText("server")?.takeIf { platform.serverCanChange } ?: platform.server)
        private set

    private val session: SessionStore = object : SessionStore {
        private var known: Tokens? = platform.secret?.let {
            try { AppJson.decodeFromString(Tokens.serializer(), it) } catch (_: IllegalArgumentException) { null }
        }
        override var tokens: Tokens?
            get() = known
            set(value) {
                platform.secret = value?.let { AppJson.encodeToString(Tokens.serializer(), it) }
                known = value
                signedInState.value = value != null
            }
    }
    private val signedInState: MutableStateFlow<Boolean> = MutableStateFlow(session.tokens != null)
    val signedIn: StateFlow<Boolean> = signedInState.asStateFlow()

    /** The last account on this phone. It stays when a session ends by itself, because its unsent readings do too. */
    var user by mutableStateOf(readJson("user", User.serializer()))
        private set

    var known by mutableStateOf(readJson("known", Known.serializer()))
        private set

    val api = Api(session, { server }, { if (arabic) "ar" else "en" }, platform.device)
    val outbox = Outbox(platform.folder / "outbox", platform.vault, api)

    private var fields: List<Field>? = readJson("fields", ListSerializer(Field.serializer()))

    fun useLanguage(arabic: Boolean) {
        this.arabic = arabic
        writeText("language", if (arabic) "ar" else "en")
    }

    /** The server writes messages in the language of the account. */
    suspend fun tellLanguage() {
        val wanted = if (arabic) "ar" else "en"
        if (signedIn.value && user?.language != wanted) keep(api.updateMe(language = wanted))
    }

    fun useServer(address: String) {
        server = address.trim()
        writeText("server", server)
    }

    fun keep(known: Known) {
        this.known = known
        writeText("known", AppJson.encodeToString(Known.serializer(), known))
    }

    fun keep(user: User) {
        if (user.id != this.user?.id) {
            known = null
            files.delete(platform.folder / "known", mustExist = false)
        }
        this.user = user
        writeText("user", AppJson.encodeToString(User.serializer(), user))
    }

    suspend fun signIn(contact: String, password: String, otp: String = "") = begin(api.signIn(contact, password, otp))

    suspend fun verify(contact: String, password: String, code: String) = begin(api.verify(contact, password, code))

    private suspend fun begin(user: User) {
        // The server itself already sends administrators and operators to the web page.
        if (user.role !in listOf("patient", "caregiver", "doctor")) {
            try { api.signOut() } finally { session.tokens = null }
            throw ApiException(403, "use_web", T.adminsUseWeb.get(arabic))
        }
        keep(user)
        useLanguage(user.language == "ar")
        sendWaiting()
    }

    /** Leave this phone clean. It works without a connection too; the server then forgets the phone after 30 days. */
    suspend fun signOut(everywhere: Boolean = false) {
        try {
            if (everywhere) api.signOutEverywhere() else api.signOut()
        } catch (error: UnreachableException) {
            if (everywhere) throw error
        } catch (error: ApiException) {
            if (error.status != 401) throw error
        }
        forget()
    }

    /** Back to the sign-in page. Unsent readings stay for the same person. */
    fun sessionEnded() { session.tokens = null }

    suspend fun forget() {
        user?.let { outbox.removeAll(it.id) }
        session.tokens = null
        user = null
        known = null
        files.delete(platform.folder / "known", mustExist = false)
        files.delete(platform.folder / "user", mustExist = false)
        files.delete(platform.folder / "last-message", mustExist = false)
        platform.signedOut()
    }

    /** The fields of the forms. The last known ones serve when there is no connection. */
    suspend fun fields(): List<Field> = try {
        api.fields().also {
            fields = it
            writeText("fields", AppJson.encodeToString(ListSerializer(Field.serializer()), it))
        }
    } catch (error: UnreachableException) {
        fields ?: throw error
    }

    /** Send what waits. Returns false when it should be tried again. */
    suspend fun sendWaiting(): Boolean {
        val owner = user?.id ?: return true
        if (!signedIn.value) return true
        return outbox.sendAll(owner).also { if (!it) platform.sendInBackground() }
    }

    val waiting get() = outbox.items.value.any { it.state == OutboxState.WAITING && it.owner == user?.id }

    /** Messages that came since the last call, for a system notification. They hold no health information. */
    suspend fun newMessages(): List<Message> {
        if (!signedIn.value) return emptyList()
        val last = readText("last-message")?.toLongOrNull() ?: 0
        val unread = api.messages(unread = true).results.filter { it.id > last }
        unread.maxOfOrNull { it.id }?.let { writeText("last-message", it.toString()) }
        return unread
    }

    fun message(error: Exception): String = when (error) {
        is ApiException -> error.detail.ifEmpty { T.failed.get(arabic) }
        is UnreachableException -> T.noConnection.get(arabic)
        else -> T.failed.get(arabic)
    }

    // ---- Small files ----

    private fun readText(name: String): String? = try {
        platform.vault.open(files.read(platform.folder / name) { readByteArray() }).decodeToString()
    } catch (_: Exception) {
        null // not there, or its key is gone
    }

    private fun <T> readJson(name: String, type: KSerializer<T>): T? = try {
        readText(name)?.let { AppJson.decodeFromString(type, it) }
    } catch (_: IllegalArgumentException) {
        null // from an earlier version of the app
    }

    private fun writeText(name: String, text: String) {
        val part = platform.folder / "$name.part"
        files.write(part) { write(platform.vault.lock(text.encodeToByteArray())) }
        files.atomicMove(part, platform.folder / name)
    }
}
