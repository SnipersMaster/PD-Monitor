package app.pdmonitor.patient

import android.Manifest
import android.app.Notification
import android.app.NotificationChannel
import android.app.NotificationManager
import android.app.PendingIntent
import android.content.Context
import android.content.Intent
import android.content.pm.PackageManager
import android.os.Build
import androidx.work.BackoffPolicy
import androidx.work.Constraints
import androidx.work.CoroutineWorker
import androidx.work.ExistingPeriodicWorkPolicy
import androidx.work.ExistingWorkPolicy
import androidx.work.NetworkType
import androidx.work.OneTimeWorkRequestBuilder
import androidx.work.PeriodicWorkRequestBuilder
import androidx.work.WorkManager
import androidx.work.WorkerParameters
import app.pdmonitor.core.ApiException
import app.pdmonitor.core.UnreachableException
import app.pdmonitor.ui.T
import java.time.Duration

private val online = Constraints.Builder().setRequiredNetworkType(NetworkType.CONNECTED).build()

/** Sends waiting readings as soon as there is a connection, also when the app is closed. */
class SendWorker(context: Context, parameters: WorkerParameters) : CoroutineWorker(context, parameters) {
    override suspend fun doWork(): Result {
        val model = (applicationContext as PatientApp).model
        // sendAll, not sendWaiting: that one would schedule this work again.
        val done = model.user?.let { !model.signedIn.value || model.outbox.sendAll(it.id) } ?: true
        return if (done) Result.success() else Result.retry()
    }

    companion object {
        fun schedule(context: Context) {
            val work = OneTimeWorkRequestBuilder<SendWorker>().setConstraints(online)
                .setBackoffCriteria(BackoffPolicy.EXPONENTIAL, Duration.ofSeconds(30)).build()
            WorkManager.getInstance(context).enqueueUniqueWork("send", ExistingWorkPolicy.KEEP, work)
        }
    }
}

/** Looks for new messages about once an hour. This needs no outside push service. */
class MessageWorker(context: Context, parameters: WorkerParameters) : CoroutineWorker(context, parameters) {
    override suspend fun doWork(): Result {
        val model = (applicationContext as PatientApp).model
        val messages = try {
            model.newMessages()
        } catch (_: UnreachableException) {
            return Result.success() // the next hour is soon enough
        } catch (_: ApiException) {
            return Result.success()
        }
        messages.firstOrNull()?.let { show(it.text, T.messages.get(model.arabic)) }
        return Result.success()
    }

    /** The server's own words, which never hold readings or names. */
    private fun show(text: String, channelName: String) {
        val context = applicationContext
        val allowed = Build.VERSION.SDK_INT < 33 ||
            context.checkSelfPermission(Manifest.permission.POST_NOTIFICATIONS) == PackageManager.PERMISSION_GRANTED
        if (!allowed) return
        val manager = context.getSystemService(NotificationManager::class.java)
        manager.createNotificationChannel(NotificationChannel("messages", channelName, NotificationManager.IMPORTANCE_DEFAULT))
        val open = PendingIntent.getActivity(context, 0, Intent(context, MainActivity::class.java), PendingIntent.FLAG_IMMUTABLE)
        val notification = Notification.Builder(context, "messages").setSmallIcon(R.drawable.ic_message)
            .setContentTitle(T.appName.get(false)).setContentText(text).setStyle(Notification.BigTextStyle().bigText(text))
            .setContentIntent(open).setAutoCancel(true).build()
        manager.notify(1, notification)
    }

    companion object {
        fun schedule(context: Context) {
            val work = PeriodicWorkRequestBuilder<MessageWorker>(Duration.ofHours(1)).setConstraints(online).build()
            WorkManager.getInstance(context).enqueueUniquePeriodicWork("messages", ExistingPeriodicWorkPolicy.KEEP, work)
        }
    }
}
