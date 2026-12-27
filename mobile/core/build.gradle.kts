import org.jetbrains.kotlin.gradle.dsl.JvmTarget

// Everything without a screen: the server's API, the readings that wait to be sent, and the checks on values.
// Android uses the jvm target.
plugins {
    alias(libs.plugins.kotlin.multiplatform)
    alias(libs.plugins.kotlin.serialization)
}

kotlin {
    jvm { compilerOptions { jvmTarget = JvmTarget.JVM_17 } }
    iosArm64()
    iosSimulatorArm64()

    sourceSets {
        commonMain.dependencies {
            api(libs.coroutines.core)
            api(libs.serialization.json)
            api(libs.datetime)
            api(libs.okio)
            implementation(libs.ktor.core)
        }
        jvmMain.dependencies { implementation(libs.ktor.okhttp) }
        iosMain.dependencies { implementation(libs.ktor.darwin) }
        commonTest.dependencies {
            implementation(kotlin("test"))
            implementation(libs.coroutines.test)
            implementation(libs.ktor.mock)
        }
    }
}

tasks.withType<Test>().configureEach {
    // The address of a server filled by `manage.py demo`. Without it, ServerTest does nothing.
    inputs.property("server", providers.environmentVariable("PD_SERVER").orElse(""))
}
