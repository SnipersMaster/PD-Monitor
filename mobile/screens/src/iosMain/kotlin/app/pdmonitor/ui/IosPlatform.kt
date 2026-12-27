@file:OptIn(ExperimentalForeignApi::class)

package app.pdmonitor.ui

import app.pdmonitor.core.Vault
import kotlinx.cinterop.ExperimentalForeignApi
import kotlinx.cinterop.alloc
import kotlinx.cinterop.memScoped
import kotlinx.cinterop.ptr
import kotlinx.cinterop.value
import okio.Path
import okio.Path.Companion.toPath
import platform.CoreFoundation.CFDictionaryAddValue
import platform.CoreFoundation.CFDictionaryCreateMutable
import platform.CoreFoundation.CFMutableDictionaryRef
import platform.CoreFoundation.CFRelease
import platform.CoreFoundation.CFTypeRefVar
import platform.CoreFoundation.kCFBooleanTrue
import platform.CoreFoundation.kCFTypeDictionaryKeyCallBacks
import platform.CoreFoundation.kCFTypeDictionaryValueCallBacks
import platform.Foundation.CFBridgingRelease
import platform.Foundation.CFBridgingRetain
import platform.Foundation.NSApplicationSupportDirectory
import platform.Foundation.NSBundle
import platform.Foundation.NSData
import platform.Foundation.NSFileManager
import platform.Foundation.NSFileProtectionCompleteUntilFirstUserAuthentication
import platform.Foundation.NSFileProtectionKey
import platform.Foundation.NSLocale
import platform.Foundation.NSSearchPathForDirectoriesInDomains
import platform.Foundation.NSURL
import platform.Foundation.NSURLIsExcludedFromBackupKey
import platform.Foundation.NSUserDomainMask
import platform.Foundation.preferredLanguages
import platform.Security.SecItemAdd
import platform.Security.SecItemCopyMatching
import platform.Security.SecItemDelete
import platform.Security.errSecSuccess
import platform.Security.kSecAttrAccessible
import platform.Security.kSecAttrAccessibleAfterFirstUnlockThisDeviceOnly
import platform.Security.kSecAttrAccount
import platform.Security.kSecAttrService
import platform.Security.kSecClass
import platform.Security.kSecClassGenericPassword
import platform.Security.kSecReturnData
import platform.Security.kSecValueData
import platform.UIKit.UIDevice

class IosPlatform(override val server: String, override val serverCanChange: Boolean) : Platform {
    override val folder: Path = run {
        val support = NSSearchPathForDirectoriesInDomains(NSApplicationSupportDirectory, NSUserDomainMask, true).first() as String
        val home = "$support/pd"
        val fresh = !NSFileManager.defaultManager.fileExistsAtPath(home)
        // iOS encrypts everything in here, and opens it after the first unlock so that sending can finish.
        NSFileManager.defaultManager.createDirectoryAtPath(
            home, true, mapOf<Any?, Any?>(NSFileProtectionKey to NSFileProtectionCompleteUntilFirstUserAuthentication), null,
        )
        NSURL.fileURLWithPath(home).setResourceValue(true, NSURLIsExcludedFromBackupKey, null)
        // The key chain outlives a deleted app. A newly installed app must not sign in as the earlier person.
        if (fresh) forget()
        home.toPath()
    }

    override val vault = object : Vault {
        override fun lock(plain: ByteArray) = plain
        override fun open(locked: ByteArray) = locked
    }

    override val device = UIDevice.currentDevice.model
    override val version = NSBundle.mainBundle.objectForInfoDictionaryKey("CFBundleShortVersionString") as? String ?: "?"
    override val arabic = (NSLocale.preferredLanguages.firstOrNull() as? String).orEmpty().startsWith("ar")

    override var secret: String?
        get() = memScoped {
            val found = alloc<CFTypeRefVar>()
            val query = query { CFDictionaryAddValue(it, kSecReturnData, kCFBooleanTrue) }
            val result = SecItemCopyMatching(query, found.ptr)
            CFRelease(query)
            if (result != errSecSuccess) return@memScoped null
            val data = CFBridgingRelease(found.value) as NSData
            data.toBytes().decodeToString()
        }
        set(value) {
            forget()
            if (value == null) return
            val data = CFBridgingRetain(value.encodeToByteArray().toData())
            val query = query {
                CFDictionaryAddValue(it, kSecValueData, data)
                CFDictionaryAddValue(it, kSecAttrAccessible, kSecAttrAccessibleAfterFirstUnlockThisDeviceOnly)
            }
            val result = SecItemAdd(query, null)
            CFRelease(query)
            CFRelease(data)
            check(result == errSecSuccess) { "Could not save the session: $result" }
        }

    private fun forget() {
        val query = query()
        SecItemDelete(query)
        CFRelease(query)
    }

    private fun query(more: (CFMutableDictionaryRef) -> Unit = {}): CFMutableDictionaryRef {
        val query = CFDictionaryCreateMutable(null, 0, kCFTypeDictionaryKeyCallBacks.ptr, kCFTypeDictionaryValueCallBacks.ptr)!!
        CFDictionaryAddValue(query, kSecClass, kSecClassGenericPassword)
        for ((key, text) in listOf(kSecAttrService to "app.pdmonitor.patient", kSecAttrAccount to "session")) {
            val words = CFBridgingRetain(text)
            CFDictionaryAddValue(query, key, words)
            CFRelease(words)
        }
        more(query)
        return query
    }
}
