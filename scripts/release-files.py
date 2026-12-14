"""Package, sign, verify and upload named release downloads. No private keys in source."""
from pathlib import Path
import argparse, base64, hashlib, json, os, re, shutil, subprocess, sys, tempfile, zipfile, platform, tarfile

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / 'release-files'
TARGETS = ('web','windows','macos','linux','android','ios-simulator','ios-device')


def run(*args, **kwargs):
    return subprocess.run(list(map(str, args)), check=True, **kwargs)


def identity():
    config = json.loads((ROOT / 'pd-app.json').read_text(encoding='utf-8'))
    version = config['version']
    if not re.fullmatch(r'[0-9]+[.][0-9]+[.][0-9]+(?:[-+][A-Za-z0-9.-]+)?', version):
        raise RuntimeError('Use a semantic version in pd-app.json')
    tag = os.environ.get('RELEASE_TAG', '')
    if tag != 'v' + version: raise RuntimeError('Release tag must be v' + version)
    sha = subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=ROOT, text=True).strip()
    tagged = subprocess.check_output(['git', 'rev-parse', '--verify', 'refs/tags/' + tag + '^{commit}'], cwd=ROOT, text=True).strip()
    if sha != tagged: raise RuntimeError('Checked-out commit must match the existing release tag')
    from build_options import app_slug
    slug = app_slug(config)
    return config, tag, sha, slug


def sign_android(apk, aab, output_apk, output_aab):
    keys = ('ANDROID_KEYSTORE_BASE64', 'ANDROID_KEYSTORE_PASSWORD', 'ANDROID_KEY_ALIAS', 'ANDROID_KEY_PASSWORD')
    if any(not os.environ.get(k) for k in keys): raise RuntimeError('Signed Android release requires all four ANDROID signing secrets; unsigned fallback is disabled')
    sdk = Path(os.environ.get('ANDROID_HOME') or os.environ.get('ANDROID_SDK_ROOT', ''))
    tools = sdk / 'build-tools/35.0.0'
    apksigner, zipalign = tools / 'apksigner', tools / 'zipalign'
    if not apksigner.is_file(): raise RuntimeError('Android build-tools 35.0.0 are required')
    run(zipalign, '-c', '-P', '16', '4', apk)
    with tempfile.TemporaryDirectory() as temporary:
        keystore = Path(temporary) / 'release.keystore'
        keystore.write_bytes(base64.b64decode(os.environ['ANDROID_KEYSTORE_BASE64'], validate=True))
        keystore.chmod(0o600)
        run(apksigner, 'sign', '--ks', keystore, '--ks-key-alias', os.environ['ANDROID_KEY_ALIAS'],
            '--ks-pass', 'env:ANDROID_KEYSTORE_PASSWORD', '--key-pass', 'env:ANDROID_KEY_PASSWORD',
            '--out', output_apk, apk)
        run(apksigner, 'verify', '--verbose', '--print-certs', output_apk)
        shutil.copy2(aab, output_aab)
        run('jarsigner', '-keystore', keystore, '-storepass:env', 'ANDROID_KEYSTORE_PASSWORD',
            '-keypass:env', 'ANDROID_KEY_PASSWORD', output_aab, os.environ['ANDROID_KEY_ALIAS'])
        result = run('jarsigner', '-verify', output_aab, capture_output=True, text=True)
        if 'jar verified.' not in result.stdout: raise RuntimeError('AAB JAR signature verification failed')


def build(target):
    identity()
    command = 'android-release' if target == 'android' else target
    run(sys.executable, ROOT / 'scripts/build.py', command, '--help-profile', os.environ['PD_HELP_PROFILE'],
        '--media-profile', 'media-none', '--mcp-profile', os.environ['PD_MCP_PROFILE'], cwd=ROOT)


def package(target):
    config, tag, sha, slug = identity()
    from build_options import load_config, description, app_slug
    from help_profiles import profile
    options = description(load_config(ROOT), profile(load_config(ROOT)))
    if target not in ('windows','macos','linux'):
        web_options = json.loads((ROOT / 'web-dist/build-options.json').read_text())
        for key in ('help_profile','media_profile','mcp_profile'):
            if web_options[key] != options[key]: raise RuntimeError('Built web options do not match release options: ' + key)
        options = web_options
    if options['media_profile'] != 'media-none': raise RuntimeError('Generated releases currently use media-none')
    base = f"{slug}-{tag}-sha{sha[:12]}"
    choices = options['help_profile'] + '-media-none-' + options['mcp_profile']
    if OUT.exists() and any(OUT.iterdir()): raise RuntimeError('release-files must be empty; use a fresh build directory')
    OUT.mkdir(exist_ok=True)
    arch = platform.machine().lower()
    if target == 'web':
        destination = OUT / f'{base}-web-wasm32-{choices}.zip'
        with zipfile.ZipFile(destination, 'w', zipfile.ZIP_DEFLATED, compresslevel=9) as archive:
            for p in sorted((ROOT / 'web-dist').rglob('*')):
                if p.is_file(): archive.write(p, p.relative_to(ROOT / 'web-dist').as_posix())
    elif target == 'android':
        apk = ROOT / 'android/app/build/outputs/apk/release/app-release-unsigned.apk'
        aab = ROOT / 'android/app/build/outputs/bundle/release/app-release.aab'
        signed = os.environ.get('ANDROID_RELEASE_SIGNING', 'unsigned') == 'signed'
        status = 'android-signed' if signed else 'android-unsigned'
        outputs = [OUT / f'{base}-android-webview-universal-{choices}-{status}.{ext}' for ext in ('apk', 'aab')]
        if signed: sign_android(apk, aab, *outputs)
        else:
            for source, destination in zip((apk, aab), outputs): shutil.copy2(source, destination)
    elif target in ('windows','macos','linux'):
        extension = '.tar.gz' if target == 'linux' else '.zip'
        old_slug = app_slug(config)
        source = ROOT / 'dist' / f"{old_slug}-{config['version']}-{target}-{arch}-{choices}{extension}"
        mode = os.environ.get(target.upper() + '_RELEASE_SIGNING', 'unsigned')
        if mode not in (('unsigned','signed','notarized') if target == 'macos' else ('unsigned','signed') if target == 'windows' else ('unsigned',)):
            raise RuntimeError('Invalid platform signing mode for ' + target)
        status = 'os-unsigned' if mode == 'unsigned' else target + '-' + mode
        destination = OUT / f'{base}-{target}-{arch}-{choices}-{status}{extension}'
        if mode == 'unsigned':
            shutil.copy2(source, destination)
            options['platform_signing'] = dict(mode='unsigned', verified=False)
        else:
            from platform_signing import sign_windows, sign_macos
            options['platform_signing'] = sign_windows(source, destination) if target == 'windows' else sign_macos(source, destination, mode)
        if os.environ.get('PD_LOCAL') == '1':
            options['native_host_commit'] = subprocess.check_output(['git','rev-parse','HEAD'],cwd=os.environ['PD_ROOT'],text=True).strip()
        else:
            options['native_host_source'] = 'crates.io'
            options['native_host_version'] = (ROOT / 'gpui-pd-version.txt').read_text(encoding='utf-8').strip()
    else:
        sdk = 'iphonesimulator' if target == 'ios-simulator' else 'iphoneos'
        app = ROOT / 'dist' / f'{app_slug(config)}-{config["version"]}-{target}-{choices}/Build/Products/Release-{sdk}/{config["name"]}.app'
        if not app.is_dir(): raise RuntimeError('iOS .app not found: ' + str(app))
        destination = OUT / f'{base}-{target}-{arch if target == "ios-simulator" else "arm64"}-{choices}-os-unsigned.app.zip'
        # ditto retains bundle metadata/symlinks on macOS.
        run('ditto', '-c', '-k', '--sequesterRsrc', '--keepParent', app, destination)
    files = [dict(name=p.name, bytes=p.stat().st_size, sha256=hashlib.sha256(p.read_bytes()).hexdigest()) for p in sorted(OUT.iterdir())]
    metadata = dict(schema_version=1, app=config['name'], version=config['version'], tag=tag,
                    commit=sha, target=target, build_options=options, files=files)
    (OUT / ('build-' + target + '.json')).write_text(json.dumps(metadata, indent=2) + '\n', encoding='utf-8')
    print('Packaged:', *(p.name for p in sorted(OUT.iterdir())), sep='\n')


def inventory():
    config, tag, sha, slug = identity()
    builds = [json.loads(p.read_text()) for p in sorted(OUT.glob('build-*.json'))]
    if not builds: raise RuntimeError('No per-target build manifests')
    settings = json.loads((ROOT / 'pages-build.json').read_text())
    if sorted(b['target'] for b in builds) != sorted(settings['release_targets']): raise RuntimeError('Missing or duplicate release target builds')
    expected = {p.name for p in OUT.glob('build-*.json')}
    for b in builds:
        if b['commit'] != sha or b['tag'] != tag: raise RuntimeError('Mixed source commits in release files')
        for key in ('help_profile','mcp_profile'):
            if b['build_options'][key] != settings[key]: raise RuntimeError('Mixed build options')
        if b['target'] in ('windows','macos'):
            requested = settings.get(b['target'] + '_signing', 'unsigned')
            actual = b['build_options'].get('platform_signing', {})
            if actual.get('mode') != requested or (requested != 'unsigned' and actual.get('verified') is not True):
                raise RuntimeError('Platform signing status does not match requested release settings')
        for f in b['files']:
            if Path(f['name']).name != f['name']: raise RuntimeError('Invalid artifact name')
            p = OUT / f['name']
            if p.stat().st_size != f['bytes'] or hashlib.sha256(p.read_bytes()).hexdigest() != f['sha256']: raise RuntimeError('Artifact checksum mismatch: ' + p.name)
            expected.add(p.name)
    if expected != {p.name for p in OUT.iterdir()}: raise RuntimeError('Unexpected files in release directory')
    manifest = dict(schema_version=1, app=config['name'], version=config['version'], tag=tag,
                    commit=sha, builds=builds, signature='Sigstore GitHub Actions OIDC bundles; not OS code signing')
    (OUT / 'release-manifest.json').write_text(json.dumps(manifest, indent=2) + '\n', encoding='utf-8')
    hashes = [(p.name, hashlib.sha256(p.read_bytes()).hexdigest()) for p in sorted(OUT.iterdir())]
    (OUT / 'SHA256SUMS').write_text(''.join(digest + '  ' + name + '\n' for name,digest in hashes), encoding='utf-8')


def sign():
    identity()
    repo = os.environ.get('GITHUB_REPOSITORY', '')
    ref = os.environ.get('GITHUB_REF', '')
    if not re.fullmatch(r'[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+', repo) or not ref.startswith('refs/'):
        raise RuntimeError('Signing requires a GitHub Actions identity')
    workflow_ref = os.environ.get('GITHUB_WORKFLOW_REF', '')
    if not workflow_ref.startswith(repo + '/.github/workflows/release.yml@refs/'):
        raise RuntimeError('Unexpected release workflow identity')
    workflow = 'https://github.com/' + workflow_ref
    files = sorted(p for p in OUT.iterdir() if p.is_file() and not p.name.endswith('.sigstore.json'))
    if not files: raise RuntimeError('No release files to sign')
    for p in files:
        bundle = p.with_name(p.name + '.sigstore.json')
        run('cosign', 'sign-blob', '--yes', '--bundle', bundle, p)
        run('cosign', 'verify-blob', '--bundle', bundle,
            '--certificate-identity', workflow,
            '--certificate-oidc-issuer', 'https://token.actions.githubusercontent.com', p)


def publish():
    config, tag, sha, slug = identity()
    files = sorted(p for p in OUT.iterdir() if p.is_file())
    primary = [p for p in files if not p.name.endswith('.sigstore.json')]
    if not primary or any(not p.with_name(p.name+'.sigstore.json').is_file() for p in primary):
        raise RuntimeError('Every download must have a Sigstore bundle before upload')
    repo = os.environ.get('GITHUB_REPOSITORY')
    if not repo: raise RuntimeError('GITHUB_REPOSITORY is required')
    notes = ROOT / 'release-notes.generated.md'
    notes.write_text(f"{config['name']} {tag} â€” commit `{sha}`\n\n"
        'Download names identify platform, architecture, help, media, MCP and platform signing status.\n\n'
        'SHA256SUMS covers the files and release manifest. Each download/checksum/manifest has a '
        '`.sigstore.json` signature bundle, verified in CI. Sigstore authenticates downloads; it does '
        'not replace Android keystore signing, Windows Authenticode or Apple signing/notarization.\n', encoding='utf-8')
    # Draft publication avoids an accidental public release; existing releases are never overwritten.
    visibility = os.environ.get('RELEASE_VISIBILITY', 'draft')
    if visibility not in ('draft','published'): raise RuntimeError('Invalid release visibility')
    run('gh', 'release', 'create', tag, '--repo', repo, '--verify-tag',
        *(['--draft'] if visibility == 'draft' else []),
        '--title', config['name'] + ' ' + tag, '--notes-file', notes, *files)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('command', choices=['check', 'build', 'package', 'inventory', 'sign', 'publish'])
    parser.add_argument('--target', choices=TARGETS, default='web')
    args = parser.parse_args()
    if args.command == 'check': identity(); print('Version tag and checkout verified')
    elif args.command == 'build': build(args.target)
    elif args.command == 'package': package(args.target)
    elif args.command == 'inventory': inventory()
    elif args.command == 'sign': sign()
    else: publish()

if __name__ == '__main__':
    try: main()
    except (RuntimeError, OSError, ValueError, subprocess.CalledProcessError) as error: sys.exit(str(error))
