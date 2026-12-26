package app.pdmonitor.core

import io.ktor.client.engine.HttpClientEngine

/** The system's way to make HTTP calls. With [once], it never sends a request a second time by itself. */
internal expect fun httpEngine(once: Boolean): HttpClientEngine
