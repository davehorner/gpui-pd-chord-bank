"""Native archive signing. Credentials are temporary and never enter release outputs."""
from pathlib import Path
import base64, json, os, plistlib, secrets, shutil, subprocess, sys, tempfile, zipfile

WINDOWS_SECRETS = ('WINDOWS_CERTIFICATE_BASE64', 'WINDOWS_CERTIFICATE_PASSWORD')
MACOS_SECRETS = ('MACOS_CERTIFICATE_BASE64', 'MACOS_CERTIFICATE_PASSWORD', 'MACOS_SIGNING_IDENTITY')
NOTARY_SECRETS = ('APPLE_ID', 'APPLE_TEAM_ID', 'APPLE_APP_SPECIFIC_PASSWORD')


def require(names):
    missing = [name for name in names if not os.environ.get(name)]
    if missing: raise RuntimeError('Missing signing secrets: ' + ', '.join(missing) + '; unsigned fallback is disabled')


def private_run(*args):
    # Some signing tools accept passwords as arguments. Never expose their command
    # line or raw exception in logs, including when certificate import fails.
    args = list(map(str, args))
    try: result = subprocess.run(args, check=False, capture_output=True, text=True)
    except OSError: raise RuntimeError(Path(args[0]).name + ' could not start') from None
    if result.returncode:
        raise RuntimeError(Path(args[0]).name + ' failed with exit code ' + str(result.returncode) + '; inspect certificate validity, signing permissions and service availability')
    return result.stdout


def signtool():
    found = shutil.which('signtool.exe')
    if found: return Path(found)
    sdk = Path(os.environ.get('ProgramFiles(x86)', 'C:/Program Files (x86)')) / 'Windows Kits/10/bin'
    versions = sorted(sdk.glob('*/x64/signtool.exe'), key=lambda p: tuple(int(n) for n in p.parent.parent.name.split('.') if n.isdigit()))
    if not versions: raise RuntimeError('Windows SDK x64 signtool.exe not found')
    return versions[-1]


def sign_windows(source, destination):
    require(WINDOWS_SECRETS)
    tool = signtool()
    with tempfile.TemporaryDirectory(prefix='pd-windows-sign-') as temporary:
        temp = Path(temporary); tree = temp / 'payload'; tree.mkdir()
        cert = temp / 'certificate.pfx'
        cert.write_bytes(base64.b64decode(os.environ['WINDOWS_CERTIFICATE_BASE64'], validate=True))
        with zipfile.ZipFile(source) as archive: archive.extractall(tree)
        binaries = sorted(p for p in tree.rglob('*') if p.is_file() and p.suffix.lower() in ('.exe','.dll'))
        if not binaries: raise RuntimeError('Windows archive contains no EXE/DLL files to sign')
        for binary in binaries:
            private_run(tool, 'sign', '/f', cert, '/p', os.environ['WINDOWS_CERTIFICATE_PASSWORD'],
                        '/fd', 'SHA256', '/tr', 'https://timestamp.digicert.com', '/td', 'SHA256', binary)
            private_run(tool, 'verify', '/pa', '/all', '/tw', binary)
        with zipfile.ZipFile(destination, 'w', zipfile.ZIP_DEFLATED, compresslevel=9) as archive:
            for p in sorted(tree.rglob('*')):
                if p.is_file(): archive.write(p, p.relative_to(tree).as_posix())
    return dict(mode='signed', verified=True, format='Authenticode', timestamp='RFC3161-SHA256', binaries=len(binaries))


def is_macho(path):
    with path.open('rb') as stream: magic = stream.read(4)
    return magic in (b'\xfe\xed\xfa\xce',b'\xce\xfa\xed\xfe',b'\xfe\xed\xfa\xcf',b'\xcf\xfa\xed\xfe',b'\xca\xfe\xba\xbe',b'\xbe\xba\xfe\xca',b'\xca\xfe\xba\xbf',b'\xbf\xba\xfe\xca')


def sign_macos(source, destination, mode):
    if mode not in ('signed','notarized'): raise RuntimeError('Invalid macOS signing mode')
    require(MACOS_SECRETS + (NOTARY_SECRETS if mode == 'notarized' else ()))
    identity = os.environ['MACOS_SIGNING_IDENTITY']
    if not identity.startswith('Developer ID Application:'): raise RuntimeError('macOS direct distribution requires a Developer ID Application identity')
    with tempfile.TemporaryDirectory(prefix='pd-macos-sign-') as temporary:
        temp = Path(temporary); tree = temp / 'payload'; tree.mkdir()
        cert = temp / 'certificate.p12'; keychain = temp / 'signing.keychain-db'
        password = secrets.token_urlsafe(32)
        cert.write_bytes(base64.b64decode(os.environ['MACOS_CERTIFICATE_BASE64'], validate=True));cert.chmod(0o600)
        private_run('ditto', '-x', '-k', source, tree)
        apps = list(tree.glob('*.app'))
        if len(apps) != 1: raise RuntimeError('Expected exactly one top-level .app in macOS archive')
        app = apps[0]
        entitlements = temp / 'shell-entitlements.plist'
        # GPUI Shell embeds a JavaScript JIT. Scope runtime memory exceptions to
        # executable code; no debugger or library-validation bypass is granted.
        entitlements.write_bytes(plistlib.dumps({'com.apple.security.cs.allow-jit':True,
                                                'com.apple.security.cs.allow-unsigned-executable-memory':True}))
        try:
            private_run('security', 'create-keychain', '-p', password, keychain)
            private_run('security', 'set-keychain-settings', '-lut', '21600', keychain)
            private_run('security', 'unlock-keychain', '-p', password, keychain)
            private_run('security', 'import', cert, '-P', os.environ['MACOS_CERTIFICATE_PASSWORD'], '-k', keychain,
                        '-T', '/usr/bin/codesign', '-T', '/usr/bin/security')
            private_run('security', 'set-key-partition-list', '-S', 'apple-tool:,apple:,codesign:', '-s', '-k', password, keychain)
            binaries = sorted((p for p in app.rglob('*') if p.is_file() and not p.is_symlink() and is_macho(p)), key=lambda p:len(p.parts), reverse=True)
            if not binaries: raise RuntimeError('macOS bundle contains no Mach-O code')
            for binary in binaries:
                binary.chmod(binary.stat().st_mode | 0o111)
                private_run('codesign', '--force', '--timestamp', '--options', 'runtime', '--keychain', keychain,
                            '--entitlements', entitlements, '--sign', identity, binary)
            # Sign nested bundles from inside out, then the outer app. --deep is
            # used for verification only, never to apply entitlements recursively.
            bundles = sorted((p for p in app.rglob('*') if p.is_dir() and not p.is_symlink() and p.suffix in ('.app','.framework','.xpc','.appex','.bundle')), key=lambda p:len(p.parts), reverse=True)
            for bundle in [*bundles, app]:
                private_run('codesign', '--force', '--timestamp', '--options', 'runtime', '--keychain', keychain,
                            '--entitlements', entitlements, '--sign', identity, bundle)
            private_run('codesign', '--verify', '--deep', '--strict', '--verbose=2', app)
            if mode == 'notarized':
                private_run('xcrun', 'notarytool', 'store-credentials', 'pd-release', '--keychain', keychain,
                            '--apple-id', os.environ['APPLE_ID'], '--team-id', os.environ['APPLE_TEAM_ID'],
                            '--password', os.environ['APPLE_APP_SPECIFIC_PASSWORD'])
                submitted = temp / 'notarize.zip'
                private_run('ditto', '-c', '-k', '--sequesterRsrc', '--keepParent', app, submitted)
                result = private_run('xcrun', 'notarytool', 'submit', submitted, '--keychain-profile', 'pd-release',
                                     '--keychain', keychain, '--wait', '--timeout', '30m', '--output-format', 'json')
                if json.loads(result).get('status') != 'Accepted': raise RuntimeError('Apple notarization did not return Accepted')
                private_run('xcrun', 'stapler', 'staple', app)
                private_run('xcrun', 'stapler', 'validate', app)
                private_run('codesign', '--verify', '--deep', '--strict', app)
                private_run('spctl', '--assess', '--type', 'execute', '--verbose=2', app)
            # Repack after stapling so the released bytes contain the ticket.
            private_run('ditto', '-c', '-k', '--sequesterRsrc', '--keepParent', app, destination)
        finally:
            active_error = sys.exc_info()[0] is not None
            if keychain.exists():
                try: private_run('security', 'delete-keychain', keychain)
                except RuntimeError:
                    if not active_error: raise
    return dict(mode=mode, verified=True, format='Developer ID Application', hardened_runtime=True, notarized=mode=='notarized')
