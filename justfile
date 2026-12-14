# Recipes use Python rather than shell-specific syntax on Windows/macOS/Linux.
# Override: just --set python python3 web
python := "python"
set windows-shell := ["powershell.exe", "-NoLogo", "-NoProfile", "-Command"]

default:
    @just --list

# Check available build prerequisites and selected source checkout.
doctor:
    {{python}} scripts/build.py doctor

# Develop the JavaScript app with hot reload.
dev:
    {{python}} scripts/build.py dev

run:
    {{python}} scripts/build.py run

check:
    {{python}} scripts/build.py check

# Show the live native shell MCP URL/PID (mcp must be enabled in pd-app.json).
mcp-info:
    {{python}} scripts/build.py mcp-info

types:
    {{python}} scripts/build.py types

# Build the custom Pd-enabled release shell (not the stock GPUI shell).
host:
    {{python}} scripts/build.py host

# Package the current OS, including the custom host and companion Pd files.
native:
    {{python}} scripts/build.py native

# Run each native recipe on that operating system.
windows:
    {{python}} scripts/build.py windows

macos:
    {{python}} scripts/build.py macos

linux:
    {{python}} scripts/build.py linux

# Build optimized UI + shared audio engine and run real WASM playback checks.
web:
    {{python}} scripts/build.py web

# Recompile the shared WASM runtime from PD_ROOT (Rust/Emscripten required).
refresh-web-runtime:
    {{python}} scripts/build.py refresh-web-runtime

prepare:
    {{python}} scripts/build.py prepare

# Generate a commit-ready Pages workflow. Optional repo configures GitHub too.
# Example: just pub-github-page yourname/your-app true
pub-github-page repo="" create="false":
    {{python}} scripts/github-pages.py --repo={{repo}} --create={{create}}

wasm: web

# Safari build, also bundled by the native iPhone wrapper.
iphone-web: web

# Requires macOS, Xcode 26+ and XcodeGen. Reuses the optimized WASM build.
ios-simulator:
    {{python}} scripts/build.py ios-simulator

# Unsigned device build; set signing in Xcode to install on a physical phone.
ios-device:
    {{python}} scripts/build.py ios-device

# Build an installable debug APK. Requires Java 17+ and Android SDK 35.
android:
    {{python}} scripts/build.py android

# Unsigned release APK and App Bundle; sign separately for distribution.
android-release:
    {{python}} scripts/build.py android-release

# Build, install and open on the selected ADB device (ANDROID_SERIAL if needed).
android-install:
    {{python}} scripts/build.py android-install

test-web:
    {{python}} scripts/build.py test-web

test:
    {{python}} scripts/test-template.py
    {{python}} scripts/test-release-files.py
    {{python}} scripts/test-platform-signing.py

# Random port by default. Set an explicit port with `just serve 8080`.
serve port="0":
    {{python}} scripts/build.py serve --port {{port}}

# Produce this machine's native package and the optimized static WASM site.
all:
    {{python}} scripts/build.py all

# Explicit independent build choices. config follows pd-app.json.
# Example: just package windows default media-none mcp-off
package target="web" help="config" media="config" mcp="config":
    {{python}} scripts/build.py {{target}} --help-profile {{help}} --media-profile {{media}} --mcp-profile {{mcp}}

sizes:
    {{python}} scripts/build.py sizes

size-audit target="web":
    {{python}} scripts/measure-packages.py --targets {{target}}


# Build without help downloads or embedded help data. Default target is WASM.
help-none target="web":
    {{python}} scripts/build.py {{target}} --help-profile help-none

# Develop against the current local PD_ROOT checkout.
run-local:
    {{python}} scripts/build.py run --local-pd

dev-local:
    {{python}} scripts/build.py dev --local-pd

host-local:
    {{python}} scripts/build.py host --local-pd
