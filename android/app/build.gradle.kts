import groovy.json.JsonSlurper
plugins { id("com.android.application") }
val config = JsonSlurper().parse(rootProject.file("../pd-app.json")) as Map<*, *>
android {
    namespace = "org.gpuipd.patchapp"
    compileSdk = 35
    defaultConfig {
        applicationId = (config["android_application_id"] ?: config["id"]).toString()
            .replace(Regex("[^A-Za-z0-9_.]"), "_")
        minSdk = 26
        targetSdk = 35
        versionCode = (config["android_version_code"] as? Number)?.toInt() ?: 1
        versionName = config["version"] as String
        resValue("string", "app_name", config["name"] as String)
    }
    sourceSets["main"].assets.srcDir("../../web-dist")
    buildFeatures { buildConfig = true }
    androidResources { noCompress += listOf("wasm", "bin", "js", "json", "pd") }
    compileOptions {
        sourceCompatibility = JavaVersion.VERSION_17
        targetCompatibility = JavaVersion.VERSION_17
    }
    // Release output is deliberately unsigned; never reuse a debug key for distribution.
}
