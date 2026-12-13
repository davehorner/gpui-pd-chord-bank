# Android app

```text
just android           # installable debug APK
just android-install   # build, install and launch on an ADB device
just android-release   # unsigned release APK and App Bundle
```

Install Java 17+ (Java 21 is tested), Android SDK platform 35 and build-tools 35,
Python 3.10+ and Node 22+. Set `ANDROID_HOME` (or `ANDROID_SDK_ROOT`); set
`JAVA_HOME` if the desired Java is not on PATH. The checked-in Gradle wrapper
downloads Gradle 8.14 on the first build, and AGP 8.9.1 resolves from Google's
Maven repository. No Android NDK, Rust compiler, npm or gpui-pd checkout is
needed for this container build. Use `ANDROID_SERIAL` to select one of several
connected ADB devices.

Outputs go to `dist/<app-name>-<version>-android-debug.apk`,
`*-android-unsigned.apk` and `*-android-unsigned.aab`. The debug APK is signed
with the local Android debug key and is suitable for device testing. Release
artifacts must be signed separately before installation/distribution; the
recipe does not manage signing keys or upload to Play.

App name, version and identity come from `pd-app.json`. Set the optional
`android_application_id` to an Android-compatible package ID; otherwise the
generic `id` is used with unsupported characters replaced by underscores.
`android_version_code` defaults to 1 and should be incremented for Play updates.

The app is a native Android Activity containing **WebView and the bundled GPUI
WASM editor**, not the native GPUI/QuickJS Android port. It uses the same
`runtime/`, `web/`, `pd-app.json` and recursively included `patch/` assets as
the Pages build. The private HTTP server binds only to 127.0.0.1 on a random
port; it supplies a trustworthy origin for WebGPU and AudioWorklet with normal
module/worker loading. It does not expose the patch over Wi-Fi or need a
remote website. The network policy allows cleartext only for that loopback host.

Tap Enable sound and use the patch's transport controls. Audio stops when the
Activity pauses; returning exposes Enable sound again. Status/navigation bars
and the keyboard have native insets outside the editor. The patch viewport
starts at its content, without rewriting saved object positions.

Android 8/API 26 is the installation minimum, not a WebGPU guarantee. Playback
needs a recent Android System WebView and supported GPU/driver. Startup gives
an explicit capability error when WebGPU is absent. The browser engine's
extension and writesf recording limits also apply. Keep Android System WebView
updated. Debug builds allow WebView inspection and report JavaScript console
messages under the `PdPatchWeb` logcat tag; release builds disable inspection.

Gradle wrapper scripts/JAR are from Gradle and use Apache-2.0 licensing.
Runtime license notices are included inside the APK alongside the app assets.

Verified on the connected Moto G 5G (2024), WebView 158: WebGPU editor rendering, visible Android status/navigation bars, left-aligned canvas, original unqualified pad clone playback, volume/mute state, and description in the editor tab. Debug APK installation and unsigned release APK/AAB builds pass.
