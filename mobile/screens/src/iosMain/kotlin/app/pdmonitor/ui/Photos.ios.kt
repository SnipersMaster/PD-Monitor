@file:OptIn(ExperimentalForeignApi::class)

package app.pdmonitor.ui

import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.runtime.rememberUpdatedState
import androidx.compose.ui.graphics.ImageBitmap
import androidx.compose.ui.graphics.toComposeImageBitmap
import app.pdmonitor.core.MAX_PHOTOS
import kotlin.coroutines.resume
import kotlinx.cinterop.ExperimentalForeignApi
import kotlinx.cinterop.addressOf
import kotlinx.cinterop.useContents
import kotlinx.cinterop.usePinned
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.IO
import kotlinx.coroutines.launch
import kotlinx.coroutines.suspendCancellableCoroutine
import kotlinx.coroutines.withContext
import org.jetbrains.skia.Image
import platform.AVFoundation.AVAuthorizationStatusDenied
import platform.AVFoundation.AVAuthorizationStatusRestricted
import platform.AVFoundation.AVCaptureDevice
import platform.AVFoundation.AVMediaTypeVideo
import platform.AVFoundation.authorizationStatusForMediaType
import platform.CoreGraphics.CGRectMake
import platform.CoreGraphics.CGSizeMake
import platform.Foundation.NSData
import platform.Foundation.dataWithBytes
import platform.PhotosUI.PHPickerConfiguration
import platform.PhotosUI.PHPickerFilter
import platform.PhotosUI.PHPickerResult
import platform.PhotosUI.PHPickerViewController
import platform.PhotosUI.PHPickerViewControllerDelegateProtocol
import platform.UIKit.UIApplication
import platform.UIKit.UIGraphicsImageRenderer
import platform.UIKit.UIGraphicsImageRendererFormat
import platform.UIKit.UIImage
import platform.UIKit.UIImageJPEGRepresentation
import platform.UIKit.UIImagePickerController
import platform.UIKit.UIImagePickerControllerDelegateProtocol
import platform.UIKit.UIImagePickerControllerOriginalImage
import platform.UIKit.UIImagePickerControllerSourceType
import platform.UIKit.UINavigationControllerDelegateProtocol
import platform.UIKit.UIViewController
import platform.UIKit.UIWindow
import platform.darwin.NSObject
import platform.posix.memcpy

@Composable
actual fun rememberPhotoSource(answer: (PhotoAnswer) -> Unit): PhotoSource {
    val scope = rememberCoroutineScope()
    val latest by rememberUpdatedState(answer)
    return remember { IosPhotoSource(scope) { latest(it) } }
}

/** Kept by the page, because iOS itself does not hold on to delegates. */
private class IosPhotoSource(private val scope: CoroutineScope, private val answer: (PhotoAnswer) -> Unit) : PhotoSource {
    override val hasCamera = UIImagePickerController.isSourceTypeAvailable(UIImagePickerControllerSourceType.UIImagePickerControllerSourceTypeCamera)

    private val camera = object : NSObject(), UIImagePickerControllerDelegateProtocol, UINavigationControllerDelegateProtocol {
        override fun imagePickerController(picker: UIImagePickerController, didFinishPickingMediaWithInfo: Map<Any?, *>) {
            val image = didFinishPickingMediaWithInfo[UIImagePickerControllerOriginalImage] as? UIImage
            picker.dismissViewControllerAnimated(true, null)
            use(1) { listOf(image?.let { UIImageJPEGRepresentation(it, 0.92)?.toBytes() }) }
        }

        override fun imagePickerControllerDidCancel(picker: UIImagePickerController) = picker.dismissViewControllerAnimated(true, null)
    }

    private val library = object : NSObject(), PHPickerViewControllerDelegateProtocol {
        override fun picker(picker: PHPickerViewController, didFinishPicking: List<*>) {
            picker.dismissViewControllerAnimated(true, null)
            val chosen = didFinishPicking.filterIsInstance<PHPickerResult>()
            if (chosen.isNotEmpty()) use(chosen.size) { chosen.map { load(it) } }
        }
    }

    private fun use(count: Int, read: suspend () -> List<ByteArray?>) {
        scope.launch {
            val good = withContext(Dispatchers.IO) { read().mapNotNull { it?.let(::acceptable) } }
            if (good.isNotEmpty()) answer(PhotoAnswer.Taken(good))
            if (good.size < count) answer(PhotoAnswer.Failed)
        }
    }

    private suspend fun load(result: PHPickerResult): ByteArray? = suspendCancellableCoroutine { waiting ->
        result.itemProvider.loadDataRepresentationForTypeIdentifier("public.image") { data, _ -> waiting.resume(data?.toBytes()) }
    }

    override fun take() {
        val allowed = AVCaptureDevice.authorizationStatusForMediaType(AVMediaTypeVideo)
        if (allowed == AVAuthorizationStatusDenied || allowed == AVAuthorizationStatusRestricted) return answer(PhotoAnswer.NotAllowed)
        show(UIImagePickerController().apply {
            sourceType = UIImagePickerControllerSourceType.UIImagePickerControllerSourceTypeCamera
            delegate = camera
        })
    }

    override fun choose() {
        val wanted = PHPickerConfiguration().apply {
            filter = PHPickerFilter.imagesFilter
            selectionLimit = MAX_PHOTOS.toLong()
        }
        show(PHPickerViewController(wanted).apply { delegate = library })
    }

    private fun show(page: UIViewController) {
        val window = UIApplication.sharedApplication.windows.filterIsInstance<UIWindow>().firstOrNull { it.isKeyWindow() }
        var top = window?.rootViewController ?: return
        while (true) top = top.presentedViewController ?: break
        top.presentViewController(page, true, null)
    }
}

/** The photo as it is when the server can read it, otherwise as JPEG: iPhones keep photos as HEIC. */
private fun acceptable(photo: ByteArray): ByteArray? {
    if (isReadable(photo) && photo.size <= MAX_PHOTO_BYTES) {
        val image = UIImage.imageWithData(photo.toData()) ?: return null
        val pixels = image.size.useContents { width * height } * image.scale * image.scale
        if (pixels <= MAX_PHOTO_PIXELS) return photo
    }
    return smaller(photo, 4000.0)
}

actual fun decodePhoto(photo: ByteArray, side: Int): ImageBitmap? =
    smaller(photo, side.toDouble())?.let { Image.makeFromEncoded(it).toComposeImageBitmap() }

/** Drawn again the right way up, at most [side] long, as JPEG. */
private fun smaller(photo: ByteArray, side: Double): ByteArray? {
    val image = UIImage.imageWithData(photo.toData()) ?: return null
    val (width, height) = image.size.useContents { width to height }
    if (width <= 0 || height <= 0) return null
    val part = minOf(1.0, side / maxOf(width, height))
    val format = UIGraphicsImageRendererFormat.defaultFormat().apply { scale = 1.0 }
    val drawn = UIGraphicsImageRenderer(CGSizeMake(width * part, height * part), format).imageWithActions {
        image.drawInRect(CGRectMake(0.0, 0.0, width * part, height * part))
    }
    return UIImageJPEGRepresentation(drawn, 0.92)?.toBytes()
}

internal fun ByteArray.toData(): NSData =
    if (isEmpty()) NSData() else usePinned { NSData.dataWithBytes(it.addressOf(0), size.toULong()) }

internal fun NSData.toBytes(): ByteArray = ByteArray(length.toInt()).also { bytes ->
    if (bytes.isNotEmpty()) bytes.usePinned { memcpy(it.addressOf(0), this.bytes, length) }
}

/** The iPhone app has no messages outside the app yet: they need Apple's push service. */
@Composable
actual fun AskForNotifications() = Unit
