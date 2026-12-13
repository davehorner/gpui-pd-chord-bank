# GitHub Release files

Run `just pub-github-page`. The Python wizard offers release triggers (`off`,
version `tags`, or `manual`), draft/published visibility, and a comma-separated
selection of targets or `all`:

| Target | Released output |
| --- | --- |
| web | Optimized WASM static-site ZIP; also Safari/iPhone web edition |
| windows | Portable executable/application ZIP |
| macos | Native .app ZIP |
| linux | Native tar.gz |
| android | Release APK and AAB, optionally keystore-signed |
| ios-simulator | Unsigned simulator .app ZIP |
| ios-device | Unsigned device .app ZIP; not an installable IPA |

Each selected target builds on its corresponding OS runner. Pages deployment
and file releases are independent; artifact-only Pages builds can also have
releases. Current generated releases use media-none. Draft visibility is the
default. No setup command commits, pushes, creates a tag or publishes.

Unattended example:

```text
python scripts/github-pages.py --non-interactive --releases tags --release-targets web,android --release-visibility draft --android-signing signed
```

Native desktop selections additionally require `--host-repository OWNER/REPO`
and `--host-ref COMMIT_SHA`, a published compatible gpui-pd commit pinned to
40 hex characters. The wizard asks for these when needed. CI cannot fetch local
uncommitted changes. Web/mobile use the committed runtime without this checkout.
Selecting all targets does not prove all platforms work: native Linux/macOS and
Apple wrapper CI still need remote/platform validation. These are generated
build jobs, not claimed completed cross-platform builds.

Commit pages-build.json, generated workflows, scripts/templates, patch/runtime
and any matching help source pack. Release tags must equal `v` plus the version
in pd-app.json, such as v0.1.0. Manual runs also require an existing matching
tag. The helper verifies the tag points to the checked-out commit before builds.
All selected builds must pass before release creation. Existing GitHub releases
are never overwritten.

## Names, checksums and signatures

Names include app/version, commit, target, architecture, help, media, MCP and
OS signing status. For example:

```text
APP-v0.1.0-sha0123456789ab-android-webview-universal-help-none-media-none-mcp-off-android-signed.apk
```

Every release includes per-target metadata, release-manifest.json, SHA256SUMS,
and a .sigstore.json signature bundle for every download, manifest and checksum
file. CI signs and verifies using GitHub OIDC and
[Sigstore Cosign](https://docs.sigstore.dev/cosign/signing/signing_with_blobs/).
No download-signing private key is stored in secrets. The release job has
id-token:write and contents:write; build jobs retain contents:read.

```text
cosign verify-blob DOWNLOAD --bundle DOWNLOAD.sigstore.json --certificate-identity https://github.com/OWNER/REPO/.github/workflows/release.yml@refs/tags/v0.1.0 --certificate-oidc-issuer https://token.actions.githubusercontent.com
```

Use the exact GITHUB_WORKFLOW_REF identity for that CI run. A manual workflow
run typically uses a branch workflow identity; the source commit still must
match the selected existing version tag. SHA-256 checksums alone are not
signatures: Sigstore bundles authenticate both downloads and checksums.

## Platform signing

The wizard asks about signing for each selected platform:

| Platform | Choices | Release filename label |
| --- | --- | --- |
| Windows | unsigned / signed | os-unsigned / windows-signed |
| macOS | unsigned / signed / notarized | os-unsigned / macos-signed / macos-notarized |
| Android | unsigned / signed | android-unsigned / android-signed |
| Linux and iOS wrappers | unsigned | os-unsigned |

Sigstore download signatures are included in all modes. Platform signing runs
first; checksums and Sigstore cover the final signed/notarized archive bytes.
Signed modes fail when secrets, tools, certificates, timestamping, or verification
fail. No silent unsigned fallback is permitted. Per-target manifests record
signing mode and verification; release aggregation rejects mismatched settings.

Select them in `just pub-github-page`, or provide flags:

```text
python scripts/github-pages.py --non-interactive --releases tags --release-targets windows,macos --windows-signing signed --macos-signing notarized --host-ref YOUR_PUBLISHED_40_CHARACTER_COMMIT_SHA
```

### Windows Authenticode secrets

Configure repository Actions secrets (Settings / Secrets and variables / Actions):

| Secret | Required value |
| --- | --- |
| `WINDOWS_CERTIFICATE_BASE64` | Base64 of an exported PKCS#12 `.pfx` code-signing certificate **including its private key** |
| `WINDOWS_CERTIFICATE_PASSWORD` | Password protecting that PFX |

Use a certificate valid for Windows Authenticode code signing. This mode supports
exportable PFX credentials; hardware-token/HSM and cloud signing providers need
separate integration. A certificate that cannot export its private key cannot
be substituted with its public certificate alone.

On the Windows runner, the helper finds x64 SignTool in the installed Windows
SDK, signs EXE/DLL files inside the application archive using SHA-256 and an
RFC 3161 timestamp from timestamp.digicert.com, then verifies every file with
Authenticode policy before repacking. Only the final archive enters release
staging; temporary PFX files are deleted. Microsoft documents the commands in
[SignTool signing and verification](https://learn.microsoft.com/en-us/windows/win32/seccrypto/using-signtool-to-sign-a-file).

### macOS Developer ID secrets

| Secret | Required value |
| --- | --- |
| `MACOS_CERTIFICATE_BASE64` | Base64 of an exported password-protected `.p12` **including its private key** |
| `MACOS_CERTIFICATE_PASSWORD` | Password protecting that P12 |
| `MACOS_SIGNING_IDENTITY` | Exact identity, e.g. `Developer ID Application: Example Company (TEAMID)` |

Use a **Developer ID Application** identity for direct distribution, not Developer
ID Installer, Apple Development or an ad-hoc identity. The helper imports it
into a temporary keychain with a randomly generated password; no persistent
keychain-password secret is needed and the user's default keychain is unchanged.
The temporary keychain is removed in a finally block, including failure paths.

Mach-O binaries and nested bundles are signed inside out with a secure timestamp
and hardened runtime. The app's embedded JavaScript JIT uses allow-jit and
allow-unsigned-executable-memory entitlements; debugger and library-validation
bypass entitlements are not enabled. Code is verified with codesign before
packaging. Signed-only mode does not contact the Apple notary service and does
not claim Gatekeeper notarization. See
[Apple distribution signing](https://developer.apple.com/documentation/xcode/creating-distribution-signed-code-for-the-mac/).

For `notarized`, also configure:

| Secret | Required value |
| --- | --- |
| `APPLE_ID` | Apple Developer account email permitted to notarize |
| `APPLE_TEAM_ID` | Developer team ID associated with the signing certificate |
| `APPLE_APP_SPECIFIC_PASSWORD` | App-specific password for that Apple ID; **not** the normal login password |

The helper stores notary credentials in the temporary keychain, submits a ZIP
through notarytool, waits up to 30 minutes and requires status Accepted. It
staples and validates the ticket on the app, rechecks the code signature and
Gatekeeper assessment, then creates the final ZIP **after stapling**. Apple
rejection, timeout or verification failure prevents release creation. An accepted
submission alone does not bypass stapling/verification. See
[Apple's notarization workflow](https://developer.apple.com/documentation/security/customizing-the-notarization-workflow/).

No iOS provisioning, App Store upload or installable IPA is implemented by these
macOS options. iOS `.app` outputs remain explicitly unsigned.

### Android secrets

| Secret | Required value |
| --- | --- |
| `ANDROID_KEYSTORE_BASE64` | Base64-encoded release keystore |
| `ANDROID_KEYSTORE_PASSWORD` | Keystore password |
| `ANDROID_KEY_ALIAS` | Key alias |
| `ANDROID_KEY_PASSWORD` | Key password |

APK signatures are checked with apksigner; AAB JAR signatures with jarsigner.
Retain the same key for updates and increment android_version_code. Unsigned
APKs are build artifacts, not installable releases.

### Supplying credentials

Keep certificates/keys outside the app and patch folders. Base64 is an encoding,
not encryption. Put it directly into the named GitHub secret; never into
pages-build.json or source control. For example, after preparing a local base64
file, `gh secret set WINDOWS_CERTIFICATE_BASE64 < certificate.pfx.base64` works
in shells with input redirection. On PowerShell use
`Get-Content -Raw certificate.pfx.base64 | gh secret set WINDOWS_CERTIFICATE_BASE64`.
Set passwords using `gh secret set SECRET_NAME`'s hidden prompt or GitHub's UI.
Never paste credentials in chat. Private material and generated release staging
are ignored by the template's `.gitignore`.

Secrets are injected only into packaging and only for the corresponding matrix
target. Signing-tool failures suppress raw command lines and output so passwords
are not exposed through exception logging. Signing tools still receive credentials
on their isolated runner; use trusted tag/manual workflows and protect release
branches/tags. No certificate or password is uploaded as a release artifact.

## Validation

`just test` runs the template, release and native-signing tests. Offline tests
cover secret requirements, wizard/workflow choices, binary verification order,
notary rejection, stapling/repacking order, temporary keychain cleanup, password
redaction, descriptive names, checksum tampering and required Sigstore bundles.
Real Authenticode, Developer ID, notarization and OIDC signing have **not** been
performed with these tests: they require valid credentials and the corresponding
CI/platform services. Validate a draft release on those runners before publishing.
