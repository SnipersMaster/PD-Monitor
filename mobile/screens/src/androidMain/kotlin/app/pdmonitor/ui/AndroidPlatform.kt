package app.pdmonitor.ui

import android.content.Context
import android.os.Build
import android.security.keystore.KeyGenParameterSpec
import android.security.keystore.KeyProperties
import app.pdmonitor.core.Vault
import java.io.File
import java.security.GeneralSecurityException
import java.security.KeyStore
import java.util.Locale
import javax.crypto.Cipher
import javax.crypto.KeyGenerator
import javax.crypto.SecretKey
import javax.crypto.spec.GCMParameterSpec
import okio.Path.Companion.toOkioPath

class AndroidPlatform(
    context: Context,
    override val version: String,
    override val server: String,
    override val serverCanChange: Boolean,
    private val onWaiting: () -> Unit,
    private val onSignedOut: () -> Unit,
) : Platform {
    private val home = File(context.noBackupFilesDir, "pd").apply { mkdirs() }
    override val folder = home.toOkioPath()
    override val vault: Vault = KeystoreVault()
    override val device = "${Build.MANUFACTURER} ${Build.MODEL}".take(80)
    override val arabic get() = Locale.getDefault().language == "ar"

    private val tokens = File(home, "session")
    override var secret: String?
        get() = try {
            if (tokens.exists()) vault.open(tokens.readBytes()).decodeToString() else null
        } catch (_: GeneralSecurityException) {
            null // the key is gone: sign in again
        }
        set(value) {
            if (value == null) {
                tokens.delete()
                return
            }
            val part = File(home, "session.part")
            part.outputStream().use {
                it.write(vault.lock(value.encodeToByteArray()))
                it.fd.sync()
            }
            check(part.renameTo(tokens)) { "Could not save the session" }
        }

    override fun sendInBackground() = onWaiting()
    override fun signedOut() = onSignedOut()
}

/** AES-GCM with a key that never leaves the phone's key store. */
private class KeystoreVault : Vault {
    private val key: SecretKey by lazy {
        val store = KeyStore.getInstance("AndroidKeyStore").apply { load(null) }
        store.getKey(NAME, null) as SecretKey? ?: KeyGenerator.getInstance(KeyProperties.KEY_ALGORITHM_AES, "AndroidKeyStore").apply {
            init(
                KeyGenParameterSpec.Builder(NAME, KeyProperties.PURPOSE_ENCRYPT or KeyProperties.PURPOSE_DECRYPT)
                    .setBlockModes(KeyProperties.BLOCK_MODE_GCM).setEncryptionPaddings(KeyProperties.ENCRYPTION_PADDING_NONE).setKeySize(256).build(),
            )
        }.generateKey()
    }

    override fun lock(plain: ByteArray): ByteArray {
        val cipher = Cipher.getInstance(METHOD).apply { init(Cipher.ENCRYPT_MODE, key) }
        return cipher.iv + cipher.doFinal(plain)
    }

    override fun open(locked: ByteArray): ByteArray {
        if (locked.size < IV + TAG / 8) throw GeneralSecurityException("Too short")
        val cipher = Cipher.getInstance(METHOD).apply { init(Cipher.DECRYPT_MODE, key, GCMParameterSpec(TAG, locked, 0, IV)) }
        return cipher.doFinal(locked, IV, locked.size - IV)
    }

    private companion object {
        const val NAME = "pd-monitor"
        const val METHOD = "AES/GCM/NoPadding"
        const val IV = 12
        const val TAG = 128
    }
}
