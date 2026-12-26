plugins {
    alias(libs.plugins.android.application)
    alias(libs.plugins.kotlin.compose)
}

fun setting(name: String) = providers.gradleProperty(name).orElse(providers.environmentVariable(name)).orNull.orEmpty()

android {
    namespace = "app.pdmonitor.patient"
    compileSdk = 37

    defaultConfig {
        applicationId = "app.pdmonitor.patient"
        minSdk = 26
        targetSdk = 36
        versionCode = 2
        versionName = "0.1.1"
        // PD_APP_SERVER fixes the server. Without it this is a test version that may use any server.
        testInstrumentationRunner = "androidx.test.runner.AndroidJUnitRunner"
        buildConfigField("String", "SERVER", "\"${setting("PD_APP_SERVER")}\"")
    }
    buildFeatures { buildConfig = true }

    // The key stays outside the repository.
    val keystore = setting("PD_KEYSTORE")
    if (keystore.isNotEmpty()) signingConfigs.create("release") {
        storeFile = file(keystore)
        storePassword = setting("PD_KEYSTORE_PASSWORD")
        keyAlias = "pd-monitor"
        keyPassword = setting("PD_KEYSTORE_PASSWORD")
    }
    buildTypes.named("release") { signingConfig = signingConfigs.findByName("release") }

    compileOptions {
        sourceCompatibility = JavaVersion.VERSION_17
        targetCompatibility = JavaVersion.VERSION_17
    }
}

dependencies {
    implementation(project(":screens"))
    implementation(libs.activity.compose)
    implementation(libs.androidx.core)
    implementation(libs.work)
    androidTestImplementation(libs.test.uiautomator)
    androidTestImplementation(libs.test.junit)
    androidTestImplementation(libs.test.runner)
}
