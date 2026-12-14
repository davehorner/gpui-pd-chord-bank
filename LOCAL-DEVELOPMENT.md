# Local Pd shell app development

This app uses the chord-bank shell template and the local gpui-pd checkout.
Its patch source is configured once in `pd-app.json`:

```json
{"patch_dir": "patch"}
```

`patch_dir` defaults to `patch`. Relative paths resolve against the project
root; explicit absolute paths also work locally. `entry` and `onload` are
relative to that directory. Nested paths and companion files are preserved.
The native shell read capability is generated from this setting. Native
packages copy the selected source into their own `patch` directory and rebase
the capability, so they do not depend on the original developer path.

`catalog_all_patches: true` lists all `.pd` files as selectable leaves, retaining
their directory hierarchy. `catalog_title` names the top group. Optional
`companion_aliases` maps a virtual relative filename to an existing companion;
it does not rewrite any upstream lesson file.

```text
just prepare
just run-local
just dev-local
just web
just serve
```

`run-local`, `dev-local`, and `host-local` build the current `PD_ROOT` source
(default: the sibling `gpui-pd` checkout). Normal `run` uses the published
version in `gpui-pd-version.txt`; `PD_SHELL` can explicitly select a host.
Local host cache identity includes the source revision/diff and features.
Use `just refresh-web-runtime` to rebuild the web runtime from the checkout;
editing only patch files needs `just web`. `runtime/runtime.json` records its
source revision and whether the checkout was modified.

The common recipes also cover Windows/macOS/Linux, Android and iPhone web/native
wrappers. Native iOS/macOS builds need their respective Apple tools and a Mac;
this local update does not establish device or signing validation.
GitHub generation remains an explicit wizard (`just pub-github-page`); no push,
deployment, registry publication or release is performed by local recipes.
