# iPhone builds

There are two entry points, sharing the same optimized GPUI WASM UI, Pd engine,
and patch assets:

* `just iphone-web` builds `web-dist/` for Safari. Use an HTTPS origin; a plain
  HTTP LAN address does not provide the secure context required by WebGPU and
  AudioWorklet. Safari 26 / iOS 26 introduced WebGPU. Tap Enable sound, then use the patch transport controls.
* `just ios-simulator` or `just ios-device`, on macOS with Xcode 26+ and XcodeGen,
  builds that site and bundles it in a native SwiftUI/UIKit app with WKWebView.
  Its private HTTP server binds only to 127.0.0.1 on a random port. The app
  carries the static assets and needs no remote server or internet connection.

Install Xcode and its iOS simulator runtime, then `brew install xcodegen just`.
The normal build reuses runtime/ and needs Python and Node; Rust/Emscripten are needed only when refreshing that runtime.
`just --set python python3 ios-simulator` works when Python is named python3.

The output is under `dist/ios-simulator/Build/Products/Release-iphonesimulator/`
or `dist/ios-device/Build/Products/Release-iphoneos/`. The device build is
unsigned. Open `ios/PatchApp.xcodeproj`, select your development team and a
connected iPhone, then build/run to sign and install it. There is no automatic
App Store upload or distribution signing.

This native app is a **WebKit container**, not the native GPUI/QuickJS shell.
The browser editor still runs GPUI compiled to WASM. The JavaScript shell app
under `app/` continues to be the desktop entry point; `web/` is the browser and
iPhone entry point. Both load the same original Pd sources. Native audio and
background playback are not provided by this wrapper; Web Audio runs while the
app is active. The browser prototype's writesf recording limitation also applies.

[GPUI's native mobile integration](https://gpui-kit.com/docs/mobile/) is a
separate, experimental path. A future native renderer/QuickJS host needs matching
GPUI platform dependencies, UIKit lifecycle and safe-area integration, shell
initialization without the desktop entry point, bundled JS/Pd asset access,
and native Pd audio-session handling. The desktop shell executable cannot
simply be repackaged as an IPA.

The Windows web build and engine regressions have passed. **The iPhone app and
Safari playback have not been built or tested on an Apple device yet.** Before
release, check launch, offline asset loading, WebGPU/WASM memory use, touch
controls, visible red/blue keys, audible stereo output, start/stop, rotation,
safe areas, audio interruptions, and foreground/background transitions. Test on
a physical iPhone as well as a simulator; simulator success is insufficient.

References: [Safari 26 WebGPU](https://webkit.org/blog/17333/webkit-features-in-safari-26-0/),
[GPUI Shell packaging](https://gpui-kit.com/shell/packaging/).

All included patch/ assets are packaged recursively, as configured by pd-app.json.
