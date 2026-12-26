package app.pdmonitor.ui

import androidx.compose.runtime.Composable
import androidx.compose.ui.graphics.ImageBitmap
import androidx.compose.ui.graphics.toComposeImageBitmap
import org.jetbrains.skia.Image

// Only for the tests, which put their own photos here.
var testPhotos: () -> PhotoAnswer = { PhotoAnswer.Failed }

@Composable
actual fun rememberPhotoSource(answer: (PhotoAnswer) -> Unit): PhotoSource = object : PhotoSource {
    override val hasCamera = true
    override fun take() = answer(testPhotos())
    override fun choose() = answer(testPhotos())
}

@Composable
actual fun AskForNotifications() = Unit

actual fun decodePhoto(photo: ByteArray, side: Int): ImageBitmap? = try {
    Image.makeFromEncoded(photo).toComposeImageBitmap()
} catch (_: IllegalArgumentException) {
    null
}
