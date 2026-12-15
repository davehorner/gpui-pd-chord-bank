# gpui-pd-chord-bank

A small JavaScript shell around gpui-pd. Put a patch and its companion files in
`patch/`, choose its entry file in `pd-app.json`, and use `just` to run, package,
or prepare a GitHub Pages deployment. A chord progression instrument is the included example.

The desktop app embeds the Pd editor with its menu and sidebar hidden. The web
and iPhone apps use the same editor compiled to WASM. Your application code is
JavaScript; the reusable host/runtime supplies GPUI and the Pd engine.

## Assistant and offline tours

This app pins published gpui-pd 0.1.7 and ships its matching WASM runtime.
The release wizard enables `mcp-on` so the Assistant and MCP bridge are available;
help remains disabled and GStreamer is excluded. Open Assistant from Window after
showing the menu. Live chat needs a signed-in Codex host; Android and browser
sessions connect through a desktop bridge. Offline assist replay does not need
a model connection. See [gpui-pd assistant setup](https://github.com/davehorner/gpui-pd/blob/v0.1.7/docs/mcp.md)
and [timeline playback](https://github.com/davehorner/gpui-pd/blob/v0.1.7/docs/assists.md).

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

Desktop recipes install **gpui-pd-shell from crates.io**, pinned by
`gpui-pd-version.txt`. Rust 1.100 and the platform GPUI build prerequisites are
needed for the first installation. No adjacent gpui-pd checkout is required.
Installations are cached under `.host/` by version and feature selection.
`PD_SHELL` may override the host for local development. `PD_ROOT` is only needed
when deliberately rebuilding the prebuilt WASM runtime with
`just refresh-web-runtime`; normal web builds use the committed runtime.

## GitHub Pages

The current repository configuration uses **artifact-only** CI because GitHub
Pages is unavailable for this private repository on the current plan. Actions
still tests and builds the complete static site; download `patch-app-web` from
a successful run. Once Pages is available, rerun the wizard and select automatic
or manual deployment. Native release jobs install the crates.io version pinned
in `gpui-pd-version.txt`; web/mobile builds use the committed runtime.

Run the Python setup wizard in your terminal:

```text
just pub-github-page
```

It asks whether to enable runtime help, whether to enable browser MCP, which
branch can deploy, and whether to deploy automatically, deploy only from
**Run workflow**, or just build a downloadable site artifact. Pages always uses
`media-none`: GStreamer is native-only. It reuses the committed optimized WASM
runtime and runs the real Pd engine smoke test.

Choices are saved in `pages-build.json` and written as explicit workflow build
flags, without changing `pd-app.json`. Help is downloaded at runtime; no help
files or source packs are staged in builds or Pages. Use `just help-none` to
build without help, or `just help-none android` for another target.
MCP defaults off for a published site. Existing custom workflows are preserved;
rerunning the wizard can update a workflow it previously generated.

For scripts/CI, skip questions and provide flags:

```text
python scripts/github-pages.py --non-interactive --help-profile help-none --mcp-profile mcp-off --deployment automatic
python scripts/github-pages.py --non-interactive --help-profile default --deployment manual --branch main
python scripts/github-pages.py --non-interactive --deployment artifact
```

Without a terminal, saved settings (or safe defaults) are used automatically;
`--interactive` forces questions. Defaults are runtime help on, MCP off, and automatic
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

## Configurable local shell app

See [local development and patch_dir configuration](LOCAL-DEVELOPMENT.md).

Window startup is configured once in `pd-app.json`: `fullwindow: true`,
`fullwindow_controls: true`, and `document_header_visible: false`. Native
desktop starts without a title bar and shows floating window controls. Dragging
any control moves the window; clicking still minimizes, maximizes/restores or
closes. Browser/mobile builds omit desktop OS controls.

## Bundled offline tours

List replay assets in `pd-app.json`; paths are relative to `patch_dir`:

```json
"assists": [
  {"id": "full-tour", "title": "Full tour", "file": "chord-bank-tour.assist.json"}
]
```

The bundled chord-bank tour covers all 131 objects and both internal subpatches.
The workspace shows Play Full tour, Pause, Resume and Stop controls even with
MCP disabled. Replay uses device narration, the virtual pointer, selections,
yellow group highlights and source references without a model or sign-in.
Playback starts on a user click; it does not auto-start audio at page load.
The assist adds approximately 11.3 MB of uncompressed patch assets. The MP4 and
private recording logs are not shipped.
