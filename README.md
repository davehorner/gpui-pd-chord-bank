# gpui-pd-shell-chord-bank

A small JavaScript shell around gpui-pd. Put a patch and its companion files in
`patch/`, choose its entry file in `pd-app.json`, and use `just` to run, package,
or prepare a GitHub Pages deployment. A chord progression instrument is the included example.

The desktop app embeds the Pd editor with its menu and sidebar hidden. The web
and iPhone apps use the same editor compiled to WASM. Your application code is
JavaScript; the reusable host/runtime supplies GPUI and the Pd engine.

## Put your patch in the folder

```text
patch/
  main.pd
  voice.pd
  samples/
    kick.wav
pd-app.json
app/                 JavaScript desktop shell
web/                 browser entry point
runtime/             shared prebuilt WASM runtime + license/provenance files
ios/                 native WebKit container
scripts/             portable Python build and GitHub setup scripts
justfile
```

Set `entry` to the path relative to `patch/` and change the app identity:

```json
{
  "id": "com.example.my-patch",
  "name": "My Patch",
  "description": "My instrument",
  "version": "0.1.0",
  "entry": "main.pd",
  "exclude": []
}
```

`pd-app.json` is the source of truth for naming. Change `name` once: desktop
window/executable, web title/loading screen, Android label, iOS product/display
name and archive/release prefixes follow it. Output filenames use the normalized
lowercase name with hyphens. The reusable templates have no app-specific name.
Application IDs are separate stable identifiers; changing a display name does
not require changing them. The original patch filename is independent too.

The optional description appears in the editor tab as `filename - description`.
An empty description displays the filename alone.

Every non-hidden file under `patch/` is discovered recursively and packaged,
preserving subdirectories and relative paths. Include abstractions, samples,
and other companion files there. `exclude` accepts file globs relative to that
folder. There is a 32 MiB patch-library limit in the current shell adapter.
The original files are never rewritten.

The app selects the original 01-chord-bank.pd and its pad.pd voice. Files are packaged byte-for-byte; no clone qualification setting or patch rewriting is needed.

## Run and build

Install [just](https://just.systems), Python 3.10+ and Node 22+. No npm packages
are needed. Use `just --set python python3 ...` if Python is named `python3`.

```text
just                     # show recipes
just doctor              # locate prerequisites
just dev                 # desktop shell with JavaScript hot reload
just run                 # desktop shell without hot reload
just check               # validate the shell app
just web                 # package and smoke-test web-dist/
just serve               # preview on a random localhost port
just native              # release package for this OS
```

Desktop recipes need a compatible **gpui-pd-shell**, rather than stock
gpui-shell. Set `PD_SHELL` to an existing host, or place the gpui-pd checkout
beside this project (override with `PD_ROOT`). The latter builds the host once
with Rust and the platform's native build prerequisites. JavaScript hot reload
does not rebuild Rust. Restart `just dev` after changing the patch file list.
Generated `app/patches.generated.js` comes from the config/folder; don't edit it.

| Recipe | Output | Build machine |
| --- | --- | --- |
| `just windows` | portable ZIP under `dist/` | Windows |
| `just macos` | ZIP containing a `.app` | macOS |
| `just linux` | portable `.tar.gz` | Linux |
| `just web` / `just wasm` / `just iphone-web` | static `web-dist/` | Windows, macOS, Linux |
| `just android` | installable debug APK | Windows, macOS, Linux + Android SDK/Java |
| `just android-release` | unsigned APK and App Bundle | Windows, macOS, Linux + Android SDK/Java |
| `just ios-simulator` | unsigned simulator `.app` | macOS + Xcode 26 + XcodeGen |
| `just ios-device` | unsigned device `.app` | macOS + Xcode 26 + XcodeGen |
| `just all` | current OS's native package and static web build | current OS |

Native desktop packages include the custom host and companions. Native builds
run on the target OS; these recipes do not cross-compile desktop executables.
Signing/notarization and iPhone provisioning remain separate release steps.
Android builds bundle the same WASM runtime in a native WebView container; see [ANDROID.md](ANDROID.md).

## GitHub Pages

The current repository configuration uses **artifact-only** CI because GitHub
Pages is unavailable for this private repository on the current plan. Actions
still tests and builds the complete static site; download `patch-app-web` from
a successful run. Once Pages is available, rerun the wizard and select automatic
or manual deployment. Native release jobs additionally need a compatible
published gpui-pd host commit; web/mobile builds use the committed runtime.

Run the Python setup wizard in your terminal:

```text
just pub-github-page
```

It asks which help libraries to ship, whether to enable browser MCP, which
branch can deploy, and whether to deploy automatically, deploy only from
**Run workflow**, or just build a downloadable site artifact. Pages always uses
`media-none`: GStreamer is native-only. It reuses the committed optimized WASM
runtime and runs the real Pd engine smoke test.

Choices are saved in `pages-build.json` and written as explicit workflow build
flags, without changing `pd-app.json`. Optional help creates or validates a
matching offline `help-packs/help-*.zip`; commit that pack for clean CI builds.
MCP defaults off for a published site. Existing custom workflows are preserved;
rerunning the wizard can update a workflow it previously generated.

For scripts/CI, skip questions and provide flags:

```text
python scripts/github-pages.py --non-interactive --help-profile help-none --mcp-profile mcp-off --deployment automatic
python scripts/github-pages.py --non-interactive --help-profile help-vanilla --deployment manual --branch main
python scripts/github-pages.py --non-interactive --deployment artifact
```

Without a terminal, saved settings (or safe defaults) are used automatically;
`--interactive` forces questions. Defaults are no help, MCP off, and automatic
deployment from the repository's default branch. No commands publish immediately.

This writes `.github/workflows/pages.yml` from the checked-in template. Review
and commit it and `pages-build.json` along with the app config, `patch/`, scripts, web sources and
`runtime/`. Commit the runtime binaries too: the clean-runner workflow verifies
their hashes, packages your patch assets, runs the actual Pd WASM smoke test,
and uploads the static result. It needs Python and Node, with **no Rust build,
npm install, or gpui-pd checkout**. Generated `dist/` and `web-dist/` stay ignored.

To configure an existing repository, install [GitHub CLI](https://cli.github.com/),
run `gh auth login`, then:

```text
just pub-github-page OWNER/REPO
# Or explicitly create a PUBLIC repository as part of setup:
just pub-github-page OWNER/REPO true
```

The optional setup initializes local Git if needed, adds a matching `origin`
without replacing another remote, and selects **GitHub Actions** as the Pages
source. It never stages, commits, pushes, or dispatches a deployment. An empty
repository may need its first reviewed commit/push before Pages setup succeeds;
rerun the setup command afterward if GitHub rejects enabling Pages on it.

After review, explicitly commit/push the chosen files to your repository's
default branch. That push runs the workflow and deploys Pages. Pull requests
build/test only. Later default-branch pushes update the site automatically.
The Actions tab and Settings â†’ Pages show build status and the deployed URL.
Relative asset URLs support project sites under `/REPO/`.

## Runtime and compatibility

The included WASM runtime is a shared binary snapshot, separate from patch
content. `runtime/runtime.json` records source revision, whether the source tree
was modified, file hashes, extensions and limitations. Keep its license notices.
To rebuild it from a suitable gpui-pd checkout:

```text
just refresh-web-runtime
```

That advanced path needs Rust's WASM target, Emscripten, a matching wasm-bindgen
CLI, and wasm-opt; see [BUILDING.md](BUILDING.md). Normal `just web` and Pages
builds reuse the checked-in runtime. Changing a `.pd` file does not rebuild it.

The current browser engine includes vanilla Pd and the reviewed ELSE keyboard,
not the complete ELSE/Cyclone libraries. Unsupported externals require a runtime
upgrade; dropping their patches into the folder does not implement them.
`writesf~` recording is explicitly disabled in this threadless browser build.
The smoke test checks loading, console errors and finite audio, but silence can
be correct for a patch needing interaction. Listen and test its controls too.

Browser audio unlocks on the first patch-control gesture. The app uses its
upper-left toggle; there is no separate Enable sound button. iPhone Safari needs a compatible
WebGPU browser (Safari/iOS 26+) and HTTPS. A plain HTTP LAN address is insufficient.

The native iPhone app is a UIKit/WebKit wrapper bundling this same WASM site,
not a native GPUI/QuickJS renderer. It remains untested on Apple hardware;
see [IPHONE.md](IPHONE.md). Windows packaging and WASM tests are verified locally;
macOS, Linux and iPhone builds need validation on those platforms. Nothing has
been published by preparing this template.




## MCP control

The shell app enables a localhost MCP endpoint for its live patch-app workspace through the mcp setting in pd-app.json. Run just dev, then just mcp-info to get its URL. See [MCP.md](MCP.md) for client configuration and control examples. This native-shell setting does not automatically connect Android/WASM to a relay.


The app config sets `"onload": "chord-automation.js"`. The app host
runs `patch/chord-automation.js` after opening the original patch. Startup adds
the automation controls only to the live document; builds leave the original
`.pd` file byte-for-byte unchanged. No embedded onload objects are required.

Help editions and measured output sizes: [PACKAGING.md](PACKAGING.md).
Use `just package TARGET HELP MEDIA MCP`, for example
`just package web help-none media-none mcp-off`. Vanilla, ELSE and Cyclone help
are independent; GStreamer and MCP have separate options. See the size matrix
and configuration examples in [PACKAGING.md](PACKAGING.md).

## Optional release files

The Pages wizard also asks which of **all seven targets** to release (or `all`),
when to release, and whether releases are drafts or published. Downloads have
extended names, SHA-256 inventories and verified Sigstore signature bundles.
The wizard offers Windows Authenticode, macOS Developer ID signing with optional
notarization, and Android keystore signing. iOS remains OS-unsigned.
See [release setup and signing](RELEASES.md).

## Credits

### Mike Moreno DSP

Thanks to **Mike Moreno DSP** (`mikemorenodsp`) for sharing these original Pure
Data patch files on Discord in `#share-your-work`:

- [01-chord-bank.pd](patch/01-chord-bank.pd) — the chord-bank patch.
- [pad.pd](patch/pad.pd) — its companion synth voice.
