package app.pdmonitor.patient

import android.os.Build
import android.os.Bundle
import androidx.activity.ComponentActivity
import androidx.activity.SystemBarStyle
import androidx.activity.compose.setContent
import androidx.activity.enableEdgeToEdge
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.collectAsState
import androidx.compose.runtime.getValue
import app.pdmonitor.ui.App

class MainActivity : ComponentActivity() {
    override fun onCreate(savedInstanceState: Bundle?) {
        // The app is always light, so the clock and battery signs are always dark.
        val light = SystemBarStyle.light(android.graphics.Color.TRANSPARENT, android.graphics.Color.TRANSPARENT)
        enableEdgeToEdge(light, light)
        super.onCreate(savedInstanceState)
        // Readings must not show in the list of recent apps.
        if (Build.VERSION.SDK_INT >= 33) setRecentsScreenshotEnabled(false)
        val model = (application as PatientApp).model
        setContent {
            val signedIn by model.signedIn.collectAsState()
            LaunchedEffect(signedIn) { if (signedIn) MessageWorker.schedule(this@MainActivity) }
            App(model)
        }
    }

    override fun onStop() {
        super.onStop()
        val model = (application as PatientApp).model
        if (model.signedIn.value && model.waiting) SendWorker.schedule(this)
    }
}
