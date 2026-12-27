package app.pdmonitor.core

import kotlin.test.AfterTest
import kotlin.test.Test
import kotlin.test.assertContentEquals
import kotlin.test.assertEquals
import kotlin.test.assertFalse
import kotlin.test.assertNull
import kotlin.test.assertTrue
import kotlinx.coroutines.test.runTest
import okio.FileSystem
import okio.SYSTEM

class OutboxTest {
    private val folder = FileSystem.SYSTEM_TEMPORARY_DIRECTORY / "outbox-${newId()}"
    private val server = FakeServer()
    private fun outbox() = Outbox(folder, FlipVault, server.api)
    private fun stored() = FileSystem.SYSTEM.listRecursively(folder).filter { FileSystem.SYSTEM.metadata(it).isRegularFile }.toList()
    private val waiting = OutboxItem(owner = 7, kind = "capd", createdAt = 1, comment = "secret words", state = OutboxState.WAITING)

    @AfterTest fun clean() = FileSystem.SYSTEM.deleteRecursively(folder)

    private fun submission(status: String) =
        200 to """{"id": "s1", "patient": 1, "kind": "capd", "status": "$status", "created_at": ""}"""
    private fun next(vararg answers: Pair<Int, String>) = server.answers.addAll(answers)
    private fun paths() = server.requests.map { it.path.removePrefix("submissions") }

    @Test
    fun `items and photos survive a restart and are not readable on disk`() = runTest {
        val outbox = outbox()
        outbox.save(waiting)
        outbox.addPhoto(waiting.id, "picture".encodeToByteArray(), "capd_log", 1)
        val contents = stored().map { file -> FileSystem.SYSTEM.read(file) { readByteString() } }
        assertEquals(2, contents.size)
        assertTrue(contents.none { it.indexOf("secret".encodeToByteArray()) >= 0 || it.indexOf("picture".encodeToByteArray()) >= 0 })

        val again = outbox()
        val item = again.items.value.single()
        assertEquals("secret words", item.comment)
        assertContentEquals("picture".encodeToByteArray(), again.photo(item.id, item.photos.single().file))
        again.removePhoto(item.id, item.photos.single().file)
        again.remove(item.id)
        assertEquals(0, stored().size)
    }

    @Test
    fun `photos are sent and then wait for a look`() = runTest {
        val outbox = outbox()
        outbox.save(waiting)
        outbox.addPhoto(waiting.id, byteArrayOf(1), "capd_log", 1)
        next(submission("pending"), 201 to """{"id": "p", "category": "capd_log"}""", submission("processing"))
        assertEquals(Delivery.Check("s1"), outbox.send(waiting.id, 7))
        assertEquals(listOf("", "/s1/photos", "/s1/read"), paths())
        assertTrue(outbox.items.value.isEmpty())
    }

    @Test
    fun `a broken attempt is taken up again`() = runTest {
        val outbox = outbox()
        outbox.save(waiting)
        outbox.addPhoto(waiting.id, byteArrayOf(1), "capd_log", 1)
        next(submission("pending"), 503 to "")
        assertFalse(outbox.sendAll(7))
        assertEquals(OutboxState.WAITING, outbox.items.value.single().state)
        // The photo and `read` had arrived after all, and only the answers were lost.
        next(submission("awaiting_confirmation"))
        assertEquals(Delivery.Check("s1"), outbox.send(waiting.id, 7))
        assertEquals(3, server.requests.size)
    }

    @Test
    fun `typed values are saved and confirmed`() = runTest {
        val outbox = outbox()
        outbox.save(waiting.copy(typed = true, values = listOf(ValueItem("capd_date", 0, "2026-12-26", true))))
        next(submission("pending"), submission("awaiting_confirmation"), submission("awaiting_confirmation"), submission("submitted"))
        assertEquals(Delivery.Sent("s1"), outbox.send(waiting.id, 7))
        assertEquals(listOf("", "/s1/read", "/s1/values", "/s1/confirm"), paths())
    }

    @Test
    fun `unusual typed values go back to the person and are never forced through`() = runTest {
        val outbox = outbox()
        outbox.save(waiting.copy(typed = true))
        next(submission("awaiting_confirmation"), submission("awaiting_confirmation"), 409 to """{"code": "look_again", "detail": ""}""")
        assertEquals(Delivery.Check("s1"), outbox.send(waiting.id, 7))
        assertEquals("""{"warnings_seen":false}""", server.requests.last().body)
    }

    @Test
    fun `a refused item stays, with the reason`() = runTest {
        val outbox = outbox()
        outbox.save(waiting)
        next(400 to """{"code": "which_patient", "detail": "Say which patient"}""")
        assertEquals(Delivery.Refused("Say which patient"), outbox.send(waiting.id, 7))
        assertEquals(OutboxState.REFUSED, outbox().items.value.single().state)
        assertTrue(outbox.sendAll(7))
        assertEquals(1, server.requests.size)
    }

    @Test
    fun `drafts and another account's readings are never sent`() = runTest {
        val outbox = outbox()
        outbox.save(waiting)
        outbox.save(waiting.copy(id = "draft", state = OutboxState.DRAFT))
        assertNull(outbox.send("draft", 7))
        assertNull(outbox.send(waiting.id, 8))
        assertTrue(outbox.sendAll(8))
        assertEquals(0, server.requests.size)
        outbox.removeAll(7)
        assertTrue(outbox.items.value.isEmpty())
    }
}
