package app.pdmonitor.patient

import android.app.Application
import android.app.NotificationManager
import androidx.work.WorkManager
import app.pdmonitor.ui.AndroidPlatform
import app.pdmonitor.ui.AppModel
import app.pdmonitor.ui.deleteForgottenPhotos

private const val TRIAL_SERVER = "https://pd-monitor-trial-nlh72.ondigitalocean.app"

class PatientApp : Application() {
    val model by lazy {
        AppModel(
            AndroidPlatform(
                this, BuildConfig.VERSION_NAME, BuildConfig.SERVER.ifEmpty { TRIAL_SERVER }, serverCanChange = BuildConfig.SERVER.isEmpty(),
                onWaiting = { SendWorker.schedule(this) },
                onSignedOut = {
                    WorkManager.getInstance(this).cancelAllWork()
                    getSystemService(NotificationManager::class.java).cancelAll()
                },
            ),
        )
    }

    override fun onCreate() {
        super.onCreate()
        deleteForgottenPhotos(this)
    }
}
