import org.jetbrains.kotlin.gradle.dsl.JvmTarget

// The app itself: every page, for both kinds of phone. The jvm target only runs the tests of the pages.
plugins {
    alias(libs.plugins.kotlin.multiplatform)
    alias(libs.plugins.kotlin.serialization)
    alias(libs.plugins.kotlin.compose)
    alias(libs.plugins.compose)
    alias(libs.plugins.android.library)
}

kotlin {
    android {
        namespace = "app.pdmonitor.ui"
        compileSdk = 37
        minSdk = 26
        compilerOptions { jvmTarget = JvmTarget.JVM_17 }
    }
    jvm { compilerOptions { jvmTarget = JvmTarget.JVM_17 } }
    listOf(iosArm64(), iosSimulatorArm64()).forEach {
        it.binaries.framework {
            baseName = "Screens"
            isStatic = true
        }
    }

    sourceSets {
        commonMain.dependencies {
            api(project(":core"))
            api(libs.compose.runtime)
            implementation(libs.compose.foundation)
            implementation(libs.compose.ui)
            implementation(libs.navigationevent)
            implementation(libs.compose.material3)
        }
        androidMain.dependencies {
            implementation(libs.activity.compose)
            implementation(libs.androidx.core)
        }
        jvmTest.dependencies {
            implementation(kotlin("test"))
            implementation(libs.compose.test)
            implementation(libs.coroutines.swing)
            implementation(compose.desktop.currentOs)
        }
    }
}

tasks.withType<Test>().configureEach {
    // A server filled by `manage.py demo`, and a folder for pictures of the pages. Without the server PagesTest does nothing.
    inputs.property("server", providers.environmentVariable("PD_SERVER").orElse(""))
    systemProperty("java.awt.headless", "true")
}
