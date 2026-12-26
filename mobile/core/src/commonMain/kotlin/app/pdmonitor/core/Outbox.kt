package app.pdmonitor.core

import kotlin.uuid.ExperimentalUuidApi
import kotlin.uuid.Uuid
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.IO
import kotlinx.coroutines.NonCancellable
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.sync.Mutex
import kotlinx.coroutines.sync.withLock
import kotlinx.coroutines.withContext
import kotlinx.serialization.Serializable
import okio.FileSystem
import okio.IOException
import okio.Path
import okio.SYSTEM
import okio.buffer
import okio.use

/** Encrypts what is kept on the phone. */
interface Vault {
    fun lock(plain: ByteArray): ByteArray
    fun open(locked: ByteArray): ByteArray
}

@Serializable
enum class OutboxState {
    /** Being put together. Never sent by itself. */
    DRAFT,

    /** The person pressed send. It goes as soon as the server can be reached. */
    WAITING,

    /** The server refused it; the person has to decide. */
    REFUSED,
}

@OptIn(ExperimentalUuidApi::class)
fun newId() = Uuid.random().toString()

@Serializable
data class OutboxPhoto(val file: String, val category: String, val number: Int = 1)

/** Readings on this phone that the server does not have yet. */
@Serializable
data class OutboxItem(
    /** Sent as `client_id`, so that sending twice makes one submission. */
    val id: String = newId(),
    /** The account that made it. Another account on the same phone must never send it. */
    val owner: Long,
    val kind: String,
    val patient: Long? = null,
    val patientName: String = "",
    val typed: Boolean = false,
    val photos: List<OutboxPhoto> = emptyList(),
    val values: List<ValueItem> = emptyList(),
    val comment: String = "",
    val createdAt: Long,
    val state: OutboxState = OutboxState.DRAFT,
    val refusal: String = "",
)

sealed interface Delivery {
    /** The server has it and it went to the doctors. */
    data class Sent(val submission: String) : Delivery

    /** The server has it, and a person has to look at the values: read from photos, or unusual. */
    data class Check(val submission: String) : Delivery

    /** The server has it, but only the patient may confirm it. */
    data class ForPatient(val submission: String) : Delivery

    /** No connection, or the server is busy. It is tried again later. */
    data object Later : Delivery
    data class Refused(val detail: String) : Delivery
    data object SignedOut : Delivery
}

/** Keeps unsent readings, encrypted, and sends them. Safe to stop at any point: the server never gets anything twice. */
class Outbox(private val folder: Path, private val vault: Vault, private val api: Api) {
    private val state = MutableStateFlow(load())
    val items: StateFlow<List<OutboxItem>> = state.asStateFlow()
    private val sending = Mutex()
    private val changing = Mutex()
    private val results = mutableMapOf<String, Delivery>()
    private val files get() = FileSystem.SYSTEM

    fun find(id: String) = items.value.firstOrNull { it.id == id }

    suspend fun save(item: OutboxItem) = changed { put(item) }

    /** Change an item, unless it has gone in the meantime. */
    suspend fun change(id: String, edit: (OutboxItem) -> OutboxItem): OutboxItem? =
        changed { find(id)?.let(edit)?.also(::put) }

    suspend fun addPhoto(id: String, photo: ByteArray, category: String, number: Int): OutboxItem? = changed {
        find(id)?.let { item ->
            val name = "${newId()}.photo"
            write(folder / id / name, photo)
            item.copy(photos = item.photos + OutboxPhoto(name, category, number)).also(::put)
        }
    }

    suspend fun removePhoto(id: String, file: String) = changed {
        find(id)?.let { item ->
            put(item.copy(photos = item.photos.filter { it.file != file }))
            files.delete(folder / id / file)
        }
        Unit
    }

    suspend fun photo(id: String, file: String): ByteArray =
        withContext(Dispatchers.IO) { vault.open(files.read(folder / id / file) { readByteArray() }) }

    suspend fun remove(id: String) = changed {
        state.value = state.value.filter { it.id != id }
        files.deleteRecursively(folder / id)
    }

    suspend fun removeAll(owner: Long) = items.value.filter { it.owner == owner }.forEach { remove(it.id) }

    /** One change at a time, and none is cut off halfway when a screen closes. */
    private suspend fun <T> changed(work: () -> T): T =
        withContext(Dispatchers.IO + NonCancellable) { changing.withLock { work() } }

    private fun put(item: OutboxItem) {
        files.createDirectories(folder / item.id)
        write(folder / item.id / ITEM, AppJson.encodeToString(OutboxItem.serializer(), item).encodeToByteArray())
        state.value = (state.value.filter { it.id != item.id } + item).sortedByDescending { it.createdAt }
    }

    /** Send everything that waits for [owner]. Returns false when something should be tried again later. */
    suspend fun sendAll(owner: Long): Boolean {
        for (item in items.value.filter { it.owner == owner && it.state == OutboxState.WAITING }.reversed()) {
            when (send(item.id, owner)) {
                Delivery.Later -> return false
                Delivery.SignedOut -> return true // it goes after the next sign-in
                else -> Unit
            }
        }
        return true
    }

    /** Send one item. If it just went in the background, this tells how that ended. Null when it is not waiting. */
    suspend fun send(id: String, owner: Long): Delivery? = sending.withLock {
        val item = find(id)?.takeIf { it.owner == owner && it.state == OutboxState.WAITING } ?: return results[id]
        val result = try {
            deliver(item)
        } catch (_: UnreachableException) {
            Delivery.Later
        } catch (_: IOException) {
            Delivery.Later // the phone's own storage
        } catch (error: ApiException) {
            when {
                error.status == 401 -> Delivery.SignedOut
                error.status == 408 || error.status == 429 || error.status >= 500 -> Delivery.Later
                else -> Delivery.Refused(error.detail)
            }
        }
        when (result) {
            is Delivery.Refused -> change(id) { it.copy(state = OutboxState.REFUSED, refusal = result.detail) }
            Delivery.Later, Delivery.SignedOut -> Unit
            else -> {
                results[id] = result
                remove(id)
            }
        }
        result
    }

    /** Each step looks at what the server already has, so it can follow an attempt that broke off anywhere. */
    private suspend fun deliver(item: OutboxItem): Delivery {
        var submission = api.start(item.id, item.kind, item.patient, item.comment)
        if (submission.status == Status.PENDING) {
            for (photo in item.photos) {
                api.addPhoto(submission.id, photo.category, photo.number, photo(item.id, photo.file))
            }
            submission = api.read(submission.id)
        }
        if (submission.status == Status.PROCESSING) return Delivery.Check(submission.id)
        if (submission.status != Status.CHECK) return Delivery.Sent(submission.id)
        if (!item.typed) return Delivery.Check(submission.id)

        // The person typed these values and pressed send, which confirms them. Anything unusual goes back to them.
        api.saveValues(submission.id, item.values, item.comment)
        return try {
            api.confirm(submission.id, warningsSeen = false)
            Delivery.Sent(submission.id)
        } catch (error: ApiException) {
            when (error.code) {
                "look_again", "not_complete" -> Delivery.Check(submission.id)
                "patient_must_confirm" -> Delivery.ForPatient(submission.id)
                else -> throw error
            }
        }
    }

    private fun load(): List<OutboxItem> = files.listOrNull(folder).orEmpty().mapNotNull { home ->
        try {
            val plain = vault.open(files.read(home / ITEM) { readByteArray() })
            AppJson.decodeFromString(OutboxItem.serializer(), plain.decodeToString())
        } catch (_: Exception) {
            null // half written when the phone stopped, or its key is gone; it cannot be read again
        }
    }.sortedByDescending { it.createdAt }

    private fun write(file: Path, plain: ByteArray) {
        val part = file.parent!! / "${file.name}.part"
        files.openReadWrite(part).use { handle ->
            handle.resize(0)
            handle.sink().buffer().use { it.write(vault.lock(plain)) }
            handle.flush() // on the disk before it replaces the old one
        }
        files.atomicMove(part, file)
    }

    private companion object {
        const val ITEM = "item"
    }
}
