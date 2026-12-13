# Browser runtime

See [README.md](README.md) for the current patch-folder app and GitHub Pages
workflow. The initial local feasibility prototype is now separated into a
reusable binary runtime under runtime/ and configurable patch assets.

`just web` packages the existing optimized runtime and runs the WASM engine
smoke test. It does not rebuild Rust. `just refresh-web-runtime` recompiles
from a compatible gpui-pd checkout when an engine upgrade is needed.

The app runs the GPUI editor in WASM and Pure Data in an AudioWorklet. The
current engine includes vanilla Pd and ELSE keyboard support. Full ELSE and
Cyclone parity is not claimed. The original patches are not rewritten;
patch assets are packaged unchanged, with local abstraction resolution handled by the engine.

The unused example recording has been removed. The default build packages
01-chord-bank.pd, pad.pd and the shared upstream reverb companion.

Prior App-specific tests verified stereo DSP, the pad abstraction,
polyphonic key highlights/note-offs, and repeated patch loading. The generic
smoke test now checks the configured patch for console errors and finite audio.
It does not infer that an interactive patch is broken just because it is silent.
Browser audio requires a user gesture; transport uses the patch's own controls.

writesf~ recording remains explicitly unavailable in this threadless browser
runtime; invoking it is rejected safely. Native desktop recording is separate.
All HTTP asset URLs are relative for GitHub Pages project subpaths. Public
hosting and the generated workflow have not been run remotely yet.
