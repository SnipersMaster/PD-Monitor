package app.pdmonitor.core

import io.ktor.client.engine.HttpClientEngine
import io.ktor.client.engine.darwin.Darwin

// iOS does not repeat a POST by itself, so both kinds are the same.
internal actual fun httpEngine(once: Boolean): HttpClientEngine = Darwin.create {
    configureSession {
        URLCache = null // health data must not end up in a cache on disk
        HTTPShouldSetCookies = false
    }
}
