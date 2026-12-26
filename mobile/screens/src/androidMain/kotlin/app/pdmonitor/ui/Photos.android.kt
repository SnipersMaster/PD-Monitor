package app.pdmonitor.ui

import android.Manifest
import android.content.Context
import android.content.pm.PackageManager
import android.graphics.Bitmap
import android.graphics.BitmapFactory
import android.graphics.Matrix
import android.media.ExifInterface
import android.net.Uri
import android.os.Build
import androidx.activity.compose.rememberLauncherForActivityResult
import androidx.activity.result.PickVisualMediaRequest
import androidx.activity.result.contract.ActivityResultContracts
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.ui.graphics.ImageBitmap
import androidx.compose.ui.graphics.asImageBitmap
import androidx.compose.ui.platform.LocalContext
import androidx.core.content.FileProvider
import app.pdmonitor.core.MAX_PHOTOS
import app.pdmonitor.core.newId
import java.io.ByteArrayInputStream
import java.io.ByteArrayOutputStream
import java.io.File
import java.io.IOException
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.launch
import kotlinx.coroutines.withContext

/** The phone's own camera app, which writes into a file of this app, and the system's photo picker. Neither needs a permission. */
@Composable
actual fun rememberPhotoSource(answer: (PhotoAnswer) -> Unit): PhotoSource {
    val context = LocalContext.current
    val scope = rememberCoroutineScope()
    var target by rememberSaveable { mutableStateOf("") } // Android may stop this app while the camera is open

    fun use(read: suspend () -> List<ByteArray>) {
        scope.launch {
            val photos = withContext(Dispatchers.IO) {
                try { read().map { acceptable(it) } } catch (_: IOException) { listOf(null) } catch (_: SecurityException) { listOf(null) }
            }
            val good = photos.filterNotNull()
            if (good.isNotEmpty()) answer(PhotoAnswer.Taken(good))
            if (good.size < photos.size) answer(PhotoAnswer.Failed)
        }
    }

    val camera = rememberLauncherForActivityResult(ActivityResultContracts.TakePicture()) { taken ->
        val file = File(cameraFolder(context), target)
        if (taken) use { listOf(file.readBytes().also { file.delete() }) } else file.delete()
    }
    val picker = rememberLauncherForActivityResult(ActivityResultContracts.PickMultipleVisualMedia(MAX_PHOTOS)) { chosen: List<Uri> ->
        if (chosen.isNotEmpty()) use {
            chosen.map { uri -> context.contentResolver.openInputStream(uri)?.use { it.readBytes() } ?: throw IOException("No photo") }
        }
    }
    return remember(camera, picker) {
        object : PhotoSource {
            override val hasCamera = context.packageManager.hasSystemFeature(PackageManager.FEATURE_CAMERA_ANY)

            override fun take() {
                target = "${newId()}.jpg"
                val file = File(cameraFolder(context), target)
                try {
                    camera.launch(FileProvider.getUriForFile(context, "${context.packageName}.photos", file))
                } catch (_: android.content.ActivityNotFoundException) {
                    answer(PhotoAnswer.Failed)
                }
            }

            override fun choose() = picker.launch(PickVisualMediaRequest(ActivityResultContracts.PickVisualMedia.ImageOnly))
        }
    }
}

private fun cameraFolder(context: Context) = File(context.cacheDir, "camera").apply { mkdirs() }

/** Photos that were taken but never came back to the app, because it was stopped. They are not encrypted. */
fun deleteForgottenPhotos(context: Context) {
    val old = System.currentTimeMillis() - 60 * 60 * 1000
    cameraFolder(context).listFiles().orEmpty().filter { it.lastModified() < old }.forEach { it.delete() }
}

/** The photo as it is when the server can read it, otherwise as JPEG. Null when it is no picture at all. */
private fun acceptable(photo: ByteArray): ByteArray? {
    val size = BitmapFactory.Options().apply { inJustDecodeBounds = true }
    BitmapFactory.decodeByteArray(photo, 0, photo.size, size)
    if (size.outWidth <= 0) return null
    val fits = photo.size <= MAX_PHOTO_BYTES && size.outWidth.toLong() * size.outHeight <= MAX_PHOTO_PIXELS
    if (isReadable(photo) && fits) return photo
    val picture = decode(photo, 4000) ?: return null
    return ByteArrayOutputStream().also { picture.compress(Bitmap.CompressFormat.JPEG, 92, it) }.toByteArray()
}

actual fun decodePhoto(photo: ByteArray, side: Int): ImageBitmap? = decode(photo, side)?.asImageBitmap()

private fun decode(photo: ByteArray, side: Int): Bitmap? {
    val options = BitmapFactory.Options().apply { inJustDecodeBounds = true }
    BitmapFactory.decodeByteArray(photo, 0, photo.size, options)
    if (options.outWidth <= 0) return null
    options.inJustDecodeBounds = false
    options.inSampleSize = 1
    while (maxOf(options.outWidth, options.outHeight) / options.inSampleSize > side) options.inSampleSize *= 2
    val picture = BitmapFactory.decodeByteArray(photo, 0, photo.size, options) ?: return null
    val turn = try {
        when (ExifInterface(ByteArrayInputStream(photo)).getAttributeInt(ExifInterface.TAG_ORIENTATION, 1)) {
            ExifInterface.ORIENTATION_ROTATE_90 -> 90f
            ExifInterface.ORIENTATION_ROTATE_180 -> 180f
            ExifInterface.ORIENTATION_ROTATE_270 -> 270f
            else -> 0f
        }
    } catch (_: IOException) {
        0f
    }
    if (turn == 0f) return picture
    return Bitmap.createBitmap(picture, 0, 0, picture.width, picture.height, Matrix().apply { postRotate(turn) }, true)
}

@Composable
actual fun AskForNotifications() {
    if (Build.VERSION.SDK_INT < 33) return
    val context = LocalContext.current
    val ask = rememberLauncherForActivityResult(ActivityResultContracts.RequestPermission()) { }
    LaunchedEffect(Unit) {
        val permission = Manifest.permission.POST_NOTIFICATIONS
        if (context.checkSelfPermission(permission) != PackageManager.PERMISSION_GRANTED) ask.launch(permission)
    }
}
