# Build details

See [README.md](README.md) for patch configuration, outputs and GitHub Pages.
Normal web/Pages builds reuse the checked-in runtime and need Python 3.10+
plus Node 22+, with no Rust, Emscripten, npm or engine checkout.

`just web` verifies runtime hashes, packages the config and patch folder,
and smoke-tests the selected patch with the actual WASM engine. `just test`
checks companion discovery and GitHub setup without network calls.

Desktop recipes use a compatible Pd-enabled host from `PD_SHELL`, or build
one from `PD_ROOT` (default: adjacent gpui-pd checkout). Building the host needs
Rust and that OS's native graphics/audio prerequisites. Packages carry the
host, JavaScript app, all included patch companions and license notices.

`just refresh-web-runtime` is the advanced source-build path. It needs a
current compatible gpui-pd checkout, Rust's wasm32-unknown-unknown target,
Emscripten under PD_ROOT/.tools/emsdk (currently 7.0.4), a wasm-bindgen CLI
matching Cargo.lock, and wasm-opt. The latter tools are discovered under
.tools/bin and .tools/emsdk/upstream/bin, or on PATH. Full paths can be set
with WASM_BINDGEN and WASM_OPT. CARGO_TARGET_DIR is honored.

The refresh recipe rebuilds/optimizes the UI and shared engine, updates
runtime provenance and hashes, then packages and tests the app. Intentionally
commit runtime changes when upgrading it. The current snapshot records a
modified development source tree, not an exact published source release.

Native package layouts follow [GPUI Shell standalone packaging](https://gpui-kit.com/shell/packaging/).
Each native desktop package is built on its own OS and is unsigned. These
packages carry the custom Pd shell rather than downloading the stock host.
Mac and Linux builds still require platform validation.

[iPhone recipes](IPHONE.md) reuse the runtime and need macOS, Xcode 26+ and
XcodeGen. The app is a WebKit container and remains untested on Apple hardware.
Use `just --set python python3 ...` when Python is named python3.

Help editions and measured output sizes: [PACKAGING.md](PACKAGING.md).
Use `just package TARGET HELP MEDIA MCP`, for example
`just package web help-none media-none mcp-off`. Vanilla, ELSE and Cyclone help
are independent; GStreamer and MCP have separate options. See the size matrix
and configuration examples in [PACKAGING.md](PACKAGING.md).

For alternate layouts, set `patch_dir` in `pd-app.json` (default `patch`); see [local development](LOCAL-DEVELOPMENT.md). Use `just run-local` or `./run.ps1 -Local` for the current gpui-pd checkout.
