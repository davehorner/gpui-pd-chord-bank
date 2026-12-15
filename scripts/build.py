"""Portable local Pd app builds. Requires Python 3.10+, no npm."""
from pathlib import Path
import argparse
import http.server
import json
import os
import platform
import plistlib
import shutil
import subprocess
import sys
import tarfile
import zipfile
from library import library, prepare, patch_directory
from help_profiles import profile, report, PROFILES, canonical
from build_options import load_config, suffix, MEDIA, MCP, require_web, mcp_profile, description, app_slug
from media_bundle import configure_sdk, bundle_windows, gst_imports

ROOT = Path(__file__).resolve().parent.parent
PD = Path(os.environ.get('PD_ROOT', ROOT.parent / 'gpui-pd')).resolve()
SYSTEM = {'Windows': 'windows', 'Darwin': 'macos', 'Linux': 'linux'}.get(platform.system())
EXE = '.exe' if SYSTEM == 'windows' else ''


def run(*args):
    print('+', ' '.join(map(str, args)), flush=True)
    subprocess.run(list(map(str, args)), cwd=PD if PD.is_dir() else ROOT, check=True)


def tool(name, *locations):
    override = os.environ.get(name.upper().replace('-', '_'))
    for candidate in [override, *locations, shutil.which(name)]:
        if candidate and Path(candidate).is_file():
            return str(Path(candidate).resolve())
    raise RuntimeError(f'{name} not found; install it or set {name.upper().replace("-", "_")}')


def target_dir():
    value = Path(os.environ.get('CARGO_TARGET_DIR', PD / 'target'))
    return value if value.is_absolute() else PD / value


def mcp_options(config):
    value = config.get('mcp', False)
    if isinstance(value, bool):
        return value, 0
    if not isinstance(value, dict):
        raise RuntimeError('mcp must be true, false or an object with enabled and port')
    enabled, port = value.get('enabled', True), value.get('port', 0)
    if not isinstance(enabled, bool) or type(port) is not int or not 0 <= port <= 65535:
        raise RuntimeError('mcp.enabled must be boolean and mcp.port must be 0..65535')
    return enabled, port


def host(build=False):
    config = load_config(ROOT)
    enabled, _ = mcp_options(config)
    if os.environ.get('PD_SHELL'):
        return Path(tool('pd-shell', os.environ['PD_SHELL']))
    configure_sdk(config,SYSTEM)
    version=(ROOT/'gpui-pd-version.txt').read_text(encoding='utf-8').strip()
    import re,hashlib
    if not re.fullmatch(r'[0-9]+\.[0-9]+\.[0-9]+',version):
        raise RuntimeError('gpui-pd-version.txt must pin a stable crates.io version')
    extensions=config.get('engine_extensions',['else'])
    if any(e not in ['else','cyclone'] for e in extensions):raise RuntimeError('engine_extensions accepts else/cyclone')
    features='shell-bindings'+''.join(',ext-'+e for e in extensions)
    if enabled or (os.environ.get('GPUI_PD_MCP_PORT') and os.environ.get('PD_MCP_PROFILE')!='mcp-off'):features+=',mcp'
    if config['media']!='media-none':features+=',media-gstreamer'
    if profile(config)=='help-none':features+=',help-none'
    if os.environ.get('PD_LOCAL')=='1':
        if not (PD/'Cargo.toml').is_file():raise RuntimeError('PD_ROOT must point to the local gpui-pd checkout')
        source=subprocess.check_output(['git','rev-parse','HEAD'],cwd=PD).strip()+subprocess.check_output(['git','diff','HEAD','--binary'],cwd=PD)
        # Include new modules and local dependency patches in the development cache key.
        for name in sorted(subprocess.check_output(['git','ls-files','--others','--exclude-standard','--','src','third_party','build.rs','Cargo.toml'],cwd=PD,text=True).splitlines()):
            path=PD/name
            if path.is_file():source+=name.encode()+path.read_bytes()
        identity=hashlib.sha256(source+features.encode()).hexdigest()[:16]
        binary=PD/'target/local-shell'/identity/('gpui-pd-shell'+EXE)
        if not binary.is_file():
            binary.parent.mkdir(parents=True,exist_ok=True)
            run('cargo','rustc','--locked','--no-default-features','--features',features,'--bin','gpui-pd-shell','--','-o',binary)
        return binary
    fingerprint=hashlib.sha256(features.encode()).hexdigest()[:12]
    installation=ROOT/'.host'/version/fingerprint
    binary=installation/'bin'/('gpui-pd-shell'+EXE)
    if not binary.is_file():
        target=Path(os.environ.get('CARGO_TARGET_DIR',ROOT/'target/published-host'))
        run('cargo','install','gpui-pd','--version','='+version,'--locked','--force',
            '--no-default-features','--features',features,'--bin','gpui-pd-shell',
            '--root',installation,'--target-dir',target)
    return binary


def shell(mode):
    config, _ = prepare()
    mcp_options(config)
    binary = host()
    env = os.environ.copy()
    if os.environ.get('PD_MCP_PROFILE')=='mcp-off':env.pop('GPUI_PD_MCP_PORT',None)
    info = ROOT / '.mcp-runtime.json'
    env.setdefault('GPUI_PD_MCP_INFO_FILE', str(info))
    child = subprocess.Popen([str(binary), mode, '-d', str(ROOT / 'app')],
                             cwd=ROOT, env=env)
    try:
        code = child.wait()
        if code: raise RuntimeError(f'Pd shell exited with status {code}')
    finally:
        if info.is_file():
            try:
                if json.loads(info.read_text())['pid'] == child.pid: info.unlink()
            except (OSError, ValueError, KeyError): pass


def native(output):
    if output != SYSTEM:
        raise RuntimeError(f'Build {output} on a {output} machine; this host is {SYSTEM}. '
                           'Native binaries and system audio/graphics libraries are OS-specific.')
    config, paths = prepare()
    if config['media']=='media-gstreamer-bundled' and output!='windows':raise RuntimeError('Bundled GStreamer collection is currently Windows-only; use media-none or media-gstreamer-system')
    binary = host(build=True)
    manifest = json.loads((ROOT / 'app/gpui-shell.json').read_text(encoding='utf-8'))
    version = manifest.get('version', '0.1.0')
    name = manifest['name']
    arch = platform.machine().lower()
    slug = app_slug(config)
    tag = f'{slug}-{version}-{output}-{arch}-{profile(config)}-{suffix(config)}'
    # Unique staging directory avoids deleting any existing user files.
    import tempfile
    dist = ROOT / 'dist'
    dist.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(prefix='pd-package-') as temporary:
        base = Path(temporary) / tag
        if output == 'macos':
            base = Path(temporary) / f'{name}.app'
            resources = base / 'Contents/Resources'
            executable = base / 'Contents/MacOS' / name
            resources.mkdir(parents=True)
            with (base / 'Contents/Info.plist').open('wb') as stream:
                plistlib.dump({'CFBundleIdentifier': manifest['id'], 'CFBundleName': name,
                              'CFBundleExecutable': name, 'CFBundlePackageType': 'APPL',
                              'CFBundleShortVersionString': version,
                              'NSMicrophoneUsageDescription': 'Pure Data audio input'}, stream)
        else:
            resources = base
            executable = base / (name + EXE)
        executable.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(binary, executable)
        executable.chmod(0o755)
        if output=='windows':
            imports=gst_imports(executable)
            if config['media']=='media-none' and imports:raise RuntimeError('Provided host imports GStreamer; rebuild with media-none: '+str(imports))
            if config['media']!='media-none' and not imports:raise RuntimeError('Provided host does not enable GStreamer')
        if config['media']=='media-gstreamer-bundled':bundle_windows(resources)
        shutil.copytree(ROOT / 'app', resources / 'app',
                        ignore=shutil.ignore_patterns('gpui-kit.d.ts', 'jsconfig.json',
                                                     'node_modules', '.*'))
        (resources / 'patch').mkdir()
        for patch in paths:
            destination = resources / 'patch' / patch
            destination.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(patch_directory(ROOT,config) / patch, destination)
        (resources/'build-options.json').write_text(json.dumps(description(config,profile(config)),indent=2)+'\n')
        packaged_manifest=resources/'app/gpui-shell.json'
        packaged=json.loads(packaged_manifest.read_text(encoding='utf-8'))
        packaged.setdefault('capabilities',{}).setdefault('fs',{})['read']=['${pluginDir}/../patch']
        packaged_manifest.write_text(json.dumps(packaged,indent=2)+'\n',encoding='utf-8')
        # Preserve the project's capability root (app/../patch), including companions.
        notices = resources / 'licenses'
        notices.mkdir(exist_ok=True)
        license_root = PD / 'public/licenses' if (PD / 'public/licenses').is_dir() else ROOT / 'runtime/licenses'
        for source in license_root.rglob('*'):
            if source.is_file():
                if config['media']=='media-none' and source.name.startswith('GStreamer-'):continue
                destination = notices / source.relative_to(license_root)
                destination.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(source, destination)
        if output == 'linux':
            artifact = dist / (tag + '.tar.gz')
            with tarfile.open(artifact, 'w:gz') as archive:
                archive.add(base, arcname=base.name)
        else:
            artifact = dist / (tag + '.zip')
            with zipfile.ZipFile(artifact, 'w', zipfile.ZIP_DEFLATED) as archive:
                for source in base.rglob('*'):
                    if source.is_file():
                        archive.write(source, source.relative_to(base.parent))
        print(f'Created {artifact}')


def refresh_web_runtime():
    site = ROOT / 'web-dist'
    require_web(load_config(ROOT))
    run(sys.executable, PD / 'scripts/build-engine.py', '--extensions', 'all',
        '--disable-threaded-recording', '--output', site / 'web/engine')
    run('cargo', 'rustc', '--locked', '--lib', '--target', 'wasm32-unknown-unknown',
        '--release', '--no-default-features', '--features', 'ui', '--', '-C', 'link-arg=-zstack-size=8388608')
    bindgen = tool('wasm-bindgen', PD / '.tools/bin' / ('wasm-bindgen' + EXE))
    optimizer = tool('wasm-opt', PD / '.tools/emsdk/upstream/bin' / ('wasm-opt' + EXE))
    run(bindgen, target_dir() / 'wasm32-unknown-unknown/release/gpui_pd.wasm',
        '--target', 'web', '--out-dir', site / 'web/wasm')
    wasm = site / 'web/wasm/gpui_pd_bg.wasm'
    optimized = wasm.with_suffix('.opt.wasm')
    run(optimizer, wasm, '-Oz', '--enable-mutable-globals', '--enable-sign-ext',
        '--enable-bulk-memory', '--enable-reference-types', '--enable-multivalue',
        '--enable-nontrapping-float-to-int', '--enable-simd', '--strip-debug',
        '--strip-producers', '-o', optimized)
    optimized.replace(wasm)
    runtime = ROOT / 'runtime'
    shutil.copytree(site / 'web/engine', runtime / 'web/engine', dirs_exist_ok=True, ignore=shutil.ignore_patterns('*.rsp'))
    shutil.copytree(site / 'web/wasm', runtime / 'web/wasm', dirs_exist_ok=True)
    for name in ['editor-host.js', 'user-pointer.js', 'fullscreen.js', 'screenshot.js', 'help-library.js', 'download-status.js', 'startup.js', 'canvas-pan.js', 'mcp-bridge.js', 'help-audition.js', 'pd-worklet.js', 'music-library.js']:
        shutil.copy2(PD / 'web' / name, runtime / 'web' / name)
    shutil.copy2(PD / 'crates/pd-runtime/web/live-engine.js', runtime / 'web/live-engine.js')
    shutil.copytree(PD / 'public/licenses', runtime / 'licenses', dirs_exist_ok=True)
    (runtime / 'extra').mkdir(exist_ok=True)
    shutil.copy2(PD / 'crates/pd-engine-sys/vendor/pure-data/extra/rev3~.pd', runtime / 'extra/rev3~.pd')
    shutil.copy2(PD / 'help-release.json', runtime / 'help-release.json')
    snapshot_runtime()
    web()


def snapshot_runtime():
    import hashlib
    runtime = ROOT / 'runtime'
    revision = subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=PD, text=True).strip()
    dirty = bool(subprocess.check_output(['git', 'status', '--porcelain'], cwd=PD, text=True).strip())
    info = dict(source='https://github.com/davehorner/gpui-pd', revision=revision,
                working_tree_modified=dirty, published_version=(ROOT/'gpui-pd-version.txt').read_text().strip(), extensions=['vanilla', 'else', 'cyclone'],
                limitations=['writesf~ recording disabled in browser'],
                files={p.relative_to(runtime).as_posix():hashlib.sha256(p.read_bytes()).hexdigest()
                       for p in sorted(runtime.rglob('*')) if p.is_file() and p.name != 'runtime.json'})
    (runtime / 'runtime.json').write_text(json.dumps(info, indent=2) + '\n', encoding='utf-8')


def web():
    require_web(load_config(ROOT))
    # The common edit/build/publish path does not require the engine checkout.
    import importlib.util
    spec = importlib.util.spec_from_file_location('package_web', ROOT / 'scripts/package-web.py')
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    module.package()
    subprocess.run(['node', str(ROOT / 'scripts/test-web.mjs'), str(ROOT / 'web-dist')], check=True, cwd=ROOT)


def ios(simulator):
    if SYSTEM != 'macos':
        raise RuntimeError('Native iOS builds require macOS with Xcode 26+ and XcodeGen')
    web()
    config, _ = prepare()
    run('xcodegen', 'generate', '--spec', ROOT / 'ios/project.yml', '--project', ROOT / 'ios')
    destination = ROOT / 'dist' / (app_slug(config) + '-' + config['version'] + '-' + ('ios-simulator' if simulator else 'ios-device') + '-' + profile(config) + '-' + suffix(config))
    run('xcodebuild', '-project', ROOT / 'ios/PatchApp.xcodeproj',
        '-scheme', 'PatchApp', '-configuration', 'Release',
        '-sdk', 'iphonesimulator' if simulator else 'iphoneos',
        '-destination', 'generic/platform=iOS Simulator' if simulator else 'generic/platform=iOS',
        '-derivedDataPath', destination, 'CODE_SIGNING_ALLOWED=NO',
        'PRODUCT_BUNDLE_IDENTIFIER=' + config['id'],
        'INFOPLIST_KEY_CFBundleDisplayName=' + config['name'],
        'PRODUCT_NAME=' + config['name'],
        'MARKETING_VERSION=' + config['version'], 'build')
    print(f'Unsigned app: {destination}/Build/Products/Release-'
          f'{"iphonesimulator" if simulator else "iphoneos"}/{config["name"]}.app')


def android(release=False, install=False):
    web()
    config, _ = prepare()
    project = ROOT / 'android'
    sdk = os.environ.get('ANDROID_HOME') or os.environ.get('ANDROID_SDK_ROOT')
    if not sdk:
        guess = (Path.home() / 'AppData/Local/Android/Sdk' if SYSTEM == 'windows'
                 else Path.home() / ('Library/Android/sdk' if SYSTEM == 'macos' else 'Android/Sdk'))
        if guess.is_dir(): sdk = str(guess)
    if not sdk or not Path(sdk).is_dir():
        raise RuntimeError('Install Android SDK platform/build-tools 35 and set ANDROID_HOME')
    (project / 'local.properties').write_text('sdk.dir=' + Path(sdk).resolve().as_posix() + '\n', encoding='utf-8')
    java_home = os.environ.get('JAVA_HOME')
    java = tool('java', Path(java_home) / 'bin' / ('java' + EXE) if java_home else None)
    args = [java, '-classpath', str(project / 'gradle/wrapper/gradle-wrapper.jar'),
            'org.gradle.wrapper.GradleWrapperMain', '--no-daemon', '--console=plain']
    args += [':app:assembleRelease', ':app:bundleRelease'] if release else [':app:assembleDebug']
    subprocess.run(args, cwd=project, check=True)
    slug = app_slug(config)
    dist = ROOT / 'dist'
    dist.mkdir(exist_ok=True)
    if release:
        outputs = [('app/build/outputs/apk/release/app-release-unsigned.apk', 'unsigned.apk'),
                   ('app/build/outputs/bundle/release/app-release.aab', 'unsigned.aab')]
    else:
        outputs = [('app/build/outputs/apk/debug/app-debug.apk', 'debug.apk')]
    for source, suffix in outputs:
        destination = dist / f'{slug}-{config["version"]}-android-{profile(config)}-{config["media"]}-{mcp_profile(config)}-{suffix}'
        shutil.copy2(project / source, destination)
        print(f'Created {destination}')
    if install:
        adb = tool('adb', Path(sdk) / 'platform-tools' / ('adb' + EXE))
        subprocess.run([adb, 'install', '-r', str(destination)], check=True)
        import re
        identity = re.sub(r'[^A-Za-z0-9_.]', '_', config.get('android_application_id', config['id']))
        subprocess.run([adb, 'shell', 'am', 'start', '-n', identity + '/org.gpuipd.patchapp.MainActivity'], check=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('command', choices=['dev', 'run', 'check', 'types', 'host',
                        'native', 'windows', 'macos', 'linux', 'web', 'wasm', 'iphone-web', 'test-web',
                        'serve', 'all', 'doctor', 'ios-simulator', 'ios-device',
                        'sizes', 'prepare', 'refresh-web-runtime', 'android', 'android-release', 'android-install', 'mcp-info'])
    parser.add_argument('--port', type=int, default=0)
    parser.add_argument('--help-profile', default='config', help='config, default, or help-none (disable runtime help)')
    parser.add_argument('--media-profile',choices=['config',*MEDIA],default='config')
    parser.add_argument('--mcp-profile',choices=['config',*MCP],default='config')
    parser.add_argument('--local-pd',action='store_true',help='Build and use the local PD_ROOT checkout instead of crates.io')
    args = parser.parse_args()
    if args.local_pd:os.environ['PD_LOCAL']='1'
    if args.help_profile!='config': os.environ['PD_HELP_PROFILE']=canonical(args.help_profile)
    if args.media_profile!='config':os.environ['PD_MEDIA_PROFILE']=args.media_profile
    if args.mcp_profile!='config':os.environ['PD_MCP_PROFILE']=args.mcp_profile
    if args.command == 'sizes':
        rows=report(ROOT,load_config(ROOT))
        destination=ROOT/'dist/help-sizes.json';destination.parent.mkdir(exist_ok=True)
        destination.write_text(json.dumps(rows,indent=2)+'\n')
        print(json.dumps(rows,indent=2))
    elif args.command == 'doctor':
        print(f'Project: {ROOT}\nPd source: {PD}\nPlatform: {SYSTEM} / {platform.machine()}')
        config=load_config(ROOT);print(json.dumps(description(config,profile(config)),indent=2))
        for name in ['cargo', 'rustup', 'node', 'just']:
            print(f'{name}: {shutil.which(name) or "MISSING"}')
        for name, path in [('wasm-bindgen', PD / '.tools/bin' / ('wasm-bindgen' + EXE)),
                           ('wasm-opt', PD / '.tools/emsdk/upstream/bin' / ('wasm-opt' + EXE))]:
            try:
                print(f'{name}: {tool(name, path)}')
            except RuntimeError as error:
                print(error)
        print(f'Emscripten: {PD / ".tools/emsdk/upstream/emscripten/emcc.py"}')
    elif args.command in ['dev', 'run', 'check', 'types']:
        shell(args.command)
    elif args.command == 'mcp-info':
        path = ROOT / '.mcp-runtime.json'
        if not path.is_file(): raise RuntimeError('Start just dev or just run with mcp enabled first')
        print(path.read_text(encoding='utf-8').strip())
    elif args.command == 'prepare':
        config,paths=prepare();print(f'{config["name"]}: {len(paths)} source assets from {config.get("patch_dir","patch")}')
    elif args.command == 'refresh-web-runtime':
        refresh_web_runtime()
    elif args.command == 'host':
        print(host(build=True))
    elif args.command in ['native', 'windows', 'linux', 'macos']:
        native(SYSTEM if args.command == 'native' else args.command)
    elif args.command in ['web','wasm','iphone-web']:
        web()
    elif args.command in ['ios-simulator', 'ios-device']:
        ios(args.command == 'ios-simulator')
    elif args.command.startswith('android'):
        android(release=args.command == 'android-release', install=args.command == 'android-install')
    elif args.command == 'test-web':
        subprocess.run(['node', str(ROOT / 'scripts/test-web.mjs'), str(ROOT / 'web-dist')], check=True, cwd=ROOT)
    elif args.command == 'serve':
        site = ROOT / 'web-dist'
        if not (site / 'index.html').is_file():
            raise RuntimeError('Run just web first')
        from functools import partial
        handler = partial(http.server.SimpleHTTPRequestHandler, directory=str(site))
        with http.server.ThreadingHTTPServer(('127.0.0.1', args.port), handler) as server:
            print(f'http://127.0.0.1:{server.server_port}/?example=01-chord-bank.pd', flush=True)
            server.serve_forever()
    elif args.command == 'all':
        native(SYSTEM)
        web()


if __name__ == '__main__':
    try:
        main()
    except (RuntimeError, subprocess.CalledProcessError) as error:
        sys.exit(str(error))
