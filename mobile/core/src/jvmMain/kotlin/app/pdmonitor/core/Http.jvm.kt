package app.pdmonitor.core

import io.ktor.client.engine.HttpClientEngine
import io.ktor.client.engine.okhttp.OkHttp
import java.util.concurrent.TimeUnit
import okhttp3.ConnectionPool

internal actual fun httpEngine(once: Boolean): HttpClientEngine = OkHttp.create {
    config {
        followRedirects(false)
        if (once) {
            retryOnConnectionFailure(false)
            connectionPool(ConnectionPool(0, 1, TimeUnit.SECONDS)) // an old connection may already be dead
        }
    }
}
