package app.pdmonitor.ui

import androidx.compose.runtime.Composable
import androidx.compose.ui.graphics.ImageBitmap
import androidx.navigationevent.NavigationEventInfo
import androidx.navigationevent.compose.NavigationBackHandler
import androidx.navigationevent.compose.rememberNavigationEventState
import app.pdmonitor.core.Vault
import okio.Path

/** What each kind of phone does in its own way. */
interface Platform {
    /** A folder of this app alone, left out of backups. */
    val folder: Path

    /** Encrypts the files in [folder]. On iPhone the system already does this. */
    val vault: Vault

    /** The sign-in tokens, in the safest place that the phone has. */
    var secret: String?

    /** Shown in the list of signed-in phones. */
    val device: String
    val version: String

    /** The server to use first, and whether a tester may type another one. */
    val server: String
    val serverCanChange: Boolean
    val arabic: Boolean

    /** Something waits to be sent: also try when the app is not open. */
    fun sendInBackground() {}

    /** Forget messages shown by the system, when somebody signs out. */
    fun signedOut() {}
}

/** Takes a photo, or lets the person choose some. The answer is a JPEG, PNG or WebP file that the server accepts. */
interface PhotoSource {
    val hasCamera: Boolean
    fun take()
    fun choose()
}

sealed interface PhotoAnswer {
    class Taken(val photos: List<ByteArray>) : PhotoAnswer
    data object Failed : PhotoAnswer
    data object NotAllowed : PhotoAnswer
}

@Composable
expect fun rememberPhotoSource(answer: (PhotoAnswer) -> Unit): PhotoSource

/** Asks once whether the app may show notifications, where the system wants that. */
@Composable
expect fun AskForNotifications()

/** The back gesture or button of the phone. */
@Composable
fun SystemBack(action: () -> Unit) =
    NavigationBackHandler(rememberNavigationEventState(NavigationEventInfo.None), onBackCompleted = action)

/** The picture the right way up, not larger than [side] on its longest side. Null when it cannot be shown. */
expect fun decodePhoto(photo: ByteArray, side: Int): ImageBitmap?

/** The server's limits: `MAX_UPLOAD_BYTES`, and a little below `MAX_PHOTO_PIXELS`. */
internal const val MAX_PHOTO_BYTES = 15 * 1024 * 1024
internal const val MAX_PHOTO_PIXELS = 48_000_000L

/** A kind of picture that the server reads. Others, such as HEIC from iPhones, are turned into JPEG first. */
internal fun isReadable(photo: ByteArray): Boolean {
    fun starts(at: Int, vararg bytes: Int) = photo.size > at + bytes.size && bytes.indices.all { photo[at + it] == bytes[it].toByte() }
    val jpeg = starts(0, 0xFF, 0xD8, 0xFF)
    val png = starts(0, 0x89, 0x50, 0x4E, 0x47)
    val webp = starts(0, 0x52, 0x49, 0x46, 0x46) && starts(8, 0x57, 0x45, 0x42, 0x50)
    return jpeg || png || webp
}
