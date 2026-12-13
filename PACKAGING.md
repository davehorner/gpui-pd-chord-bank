# Package contents and size controls

Build with explicit, independent choices:

```text
just package TARGET HELP MEDIA MCP
just package windows help-none media-none mcp-off
just package web help-vanilla media-none mcp-off
just package android-release help-vanilla-cyclone media-none mcp-off
just package windows help-else media-gstreamer-bundled mcp-off
```

Omit optional arguments or use `config` to follow `pd-app.json`. These commands
build locally; they do not commit, push, publish or sign release apps. Python
implements the portable recipes; no npm or JavaScript bundler is needed.

## Configure each payload

```json
{
  "help": {"vanilla": false, "else": false, "cyclone": false},
  "media": "media-none",
  "mcp": false,
  "engine_extensions": ["else"]
}
```

Each help flag is independent. One-build overrides are `help-none`,
`help-vanilla`, `help-else`, `help-cyclone`, `help-vanilla-else`,
`help-vanilla-cyclone`, `help-else-cyclone`, and `help-all`.
The old unprefixed aliases remain accepted. `PD_HELP_PROFILE`,
`PD_MEDIA_PROFILE` and `PD_MCP_PROFILE` also override config.

| Media choice | What ships / what is required |
| --- | --- |
| `media-none` (default) | No GStreamer feature or runtime. Normal Pd synthesis and native soundfile support remain available. |
| `media-gstreamer-system` | Native decoder support; no GStreamer runtime copied. User must install a compatible runtime/plugins. |
| `media-gstreamer-bundled` | Native decoder support plus a curated Windows audio runtime and license notices. |

GStreamer is optional and was **not shipped in the previous default packages**.
It adds audio decoding, not video playback. Bundling currently supports Windows
only; other desktops can use system/off modes. WASM, Android WebView and iPhone
WebKit outputs require `media-none` and reject incompatible choices early.

`mcp-off` removes the native MCP feature/server and disables browser MCP
connections. `mcp-on` enables development control. Browser bridge support code
remains in the shared JavaScript, without a native server. The checked-in Chord
Bank development config enables MCP; use `mcp-off` for a smaller release.

Help selects documentation/assets, **not DSP implementations**.
`engine_extensions` selects reviewed native ELSE/Cyclone code. The included patch needs
ELSE for its keyboard. The committed WASM engine is separately versioned in
`runtime/runtime.json`: vanilla plus ELSE keyboard support, not full ELSE or
Cyclone. Adding help does not implement missing objects. GStreamer builds also
enable the native ELSE feature used by the decoder adapter.

## Targets

| Target | Output / required build machine |
| --- | --- |
| `web`, `wasm`, `iphone-web` | Static `web-dist/`; Python, Node and committed runtime |
| `windows`, `macos`, `linux`, `native` | ZIP, .app ZIP or tar.gz; build on matching OS with Rust/native GPUI prerequisites |
| `android`, `android-install` | Debug signed APK; JDK 17+, SDK 35; install needs ADB device |
| `android-release` | Unsigned release APK and AAB; SDK/JDK; sign separately |
| `ios-simulator`, `ios-device` | .app; macOS, Xcode and XcodeGen; device provisioning/signing separate |
| `all` | Current OS native package plus web; use media-none |

Archives include help/media/MCP choices in their names. `web-dist/` is replaced
by the latest build. `build-options.json` records effective choices and engine
scope. Desktop archives include the host, app, patch companions and licenses.
Launch the extracted Windows app from its directory with:

```powershell
# NAME is pd-app.json's name
& '.\NAME.exe' run -d app
```

Linux uses `./NAME run -d app` (NAME from pd-app.json); macOS executable/resources live under
`Contents/MacOS` and `Contents/Resources`. Android and iPhone wrap the WASM app.
No Apple/Linux sizes or device validation are inferred from Windows.

## Help sources

Help and companions are copied byte-for-byte from the adjacent reviewed
`gpui-pd` checkout (`PD_ROOT` overrides it). Vanilla retains its pinned support
pack, including extra abstractions/audio. Only selected help metadata/search
is included; no-help carries none. Upstream help remains unchanged.
Menu/sidebar visibility still follows app config.

For offline builds or Pages CI, generate a matching source pack:

```text
just help-pack help-else-cyclone
```

Include `help-packs/help-else-cyclone.zip` alongside the app. Schema-2 packs
contain original assets, selected metadata/catalog and SHA-256 checksums.
Regenerate old packs after updating the runtime/help schema. No downloads or
source pack are needed for `help-none`. Packs are build inputs; their ZIP is
not shipped as a second copy. `help/` and `app/help.generated.js` are ignored
staging files. Run builds sequentially because they share staging.

Custom native hosts omit `bundled-library` and embedded metadata/search using
`--no-default-features`. Packaging cannot strip content from an arbitrary
`PD_SHELL` executable. Windows packaging checks GStreamer DLL imports against
the chosen media mode and rejects mismatches.

## Measured sizes

Local Windows AMD64 release snapshots on 2026-12-13, **MiB** (1,048,576 bytes).
Main matrix: `media-none`, `mcp-on`. Totals include workers, engine, application
patch, selected help/metadata and license notices.

| Help | Windows ZIP | Web directory | Web ZIP | Android APK | Android AAB |
| --- | ---: | ---: | ---: | ---: | ---: |
| help-none | 15.67 | 15.80 | 5.97 | 15.80 | 6.00 |
| help-vanilla | 17.13 | 19.32 | 7.22 | 19.31 | 7.26 |
| help-else | 23.80 | 33.39 | 13.41 | 33.39 | 13.46 |
| help-cyclone | 18.10 | 23.17 | 8.24 | 23.17 | 8.28 |
| help-vanilla-else | 25.29 | 36.90 | 14.65 | 36.90 | 14.72 |
| help-vanilla-cyclone | 19.58 | 26.68 | 9.49 | 26.68 | 9.54 |
| help-else-cyclone | 26.25 | 40.76 | 15.68 | 40.75 | 15.74 |
| help-all | 27.68 | 44.27 | 16.93 | 44.27 | 17.00 |

Android APK assets remain uncompressed for WASM/bin/JS/JSON/Pd; AAB is a
compressed upload, not an installed/download size. Web ZIP is an actual archive;
report gzip totals apply only if the server compresses every file. Actual
network transfer depends on response headers.

Additional Windows no-help options:

| Media / MCP | Windows ZIP | Expanded package |
| --- | ---: | ---: |
| media-none / mcp-on | 15.67 | 38.56 |
| media-none / mcp-off | 15.03 | 36.87 |
| media-gstreamer-system / mcp-on | 15.72 | 38.69 |
| media-gstreamer-bundled / mcp-on | 21.11 | 51.58 |

The optimized UI WASM fell from **22.96 to 14.21 MiB**, chiefly by removing
unselected embedded metadata/search. The engine remains **1.22 MiB**.
Native host: **38.50 MiB with MCP**, **36.82 MiB without**; the preceding host
with embedded library was **64.56 MiB**. These are local build comparisons.

Other available reductions: omit unused help sets, exclude unused patch samples
with config globs, disable MCP, and compile only required native DSP extensions.
Packages already omit symbols/PDBs, development headers/import libraries, and
unused full-SDK/video plugins. Further font/icon/runtime reductions need separate
compatibility measurements; no savings are claimed for them.

## Bundled GStreamer audit

The Windows collector takes ten audio plugins from the selected SDK:
coreelements, typefindfunctions, playback, audioconvert, app, audioparsers,
wavparse, flac, mpg123 and id3demux. It follows PE DLL dependencies and ships
30 runtime files, about **11.42 MiB**, plus **1.49 MiB** of SDK notices.
`gstreamer-bundle.json` records versions, plugin licenses, binary hashes and
remaining system dependencies. SDK notices can describe additional components;
the binary inventory identifies what was actually copied.

Plugins reporting GPL/AGPL are rejected. This is not a blanket legal assessment;
retain the license notices and review your distribution obligations. The tested
bundle contains no FFmpeg/x264/x265 binaries. MP3 and FLAC decoded and played
from an extracted ZIP with GStreamer SDK paths/environment removed. This checks
SDK independence on this Windows installation, not a pristine VM or removal of
OS/VC runtime requirements. The default host has no GStreamer DLL imports.

## Reproduce

```text
just sizes
just size-audit web
python scripts/measure-packages.py --targets web android native
python scripts/measure-packages.py --targets native --help-profiles help-none --media-profile media-gstreamer-bundled --mcp-profile mcp-on
python scripts/test-help-profiles.py
python scripts/test-build-options.py
```

The audit defaults to all eight help combinations. Mode-specific reports live
under `dist/package-sizes-MEDIA-MCP.json`; `--append` replaces measured rows
without losing other selected help profiles. [PACKAGE-SIZES.json](PACKAGE-SIZES.json)
is the checked-in snapshot of exact bytes. Builds, SDK/runtime upgrades, target
architecture and patch content change sizes. Smoke tests check loading and finite
audio; silence may be correct for patches requiring interaction.

## Pages setup wizard

`just pub-github-page` asks for help content, MCP, deployment mode and branch in
an interactive terminal. `pages-build.json` saves the selections separately
from local app defaults. The workflow receives explicit build flags and always
uses media-none. Choose automatic deployment, manual workflow_dispatch deployment,
or artifact-only builds. Optional help requires the matching source ZIP in Git;
the wizard generates/validates it locally. It never commits or pushes. See the
[README](README.md#github-pages) for unattended flags and repository setup.

## Optional release files

The Pages wizard also asks which of **all seven targets** to release (or `all`),
when to release, and whether releases are drafts or published. Downloads have
extended names, SHA-256 inventories and verified Sigstore signature bundles.
The wizard offers Windows Authenticode, macOS Developer ID signing with optional
notarization, and Android keystore signing. iOS remains OS-unsigned.
See [release setup and signing](RELEASES.md).
