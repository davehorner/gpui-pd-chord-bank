"""Generate the Pages workflow; optionally configure a GitHub repository via gh.

Never stages, commits, pushes, or dispatches a deployment. Remote setup requires
an explicit --repo or wizard selection; public creation requires an explicit choice.
"""
from pathlib import Path
import argparse
import json
import re
import subprocess
import sys
from help_profiles import PROFILES, canonical, export_pack

ROOT = Path(__file__).resolve().parent.parent


def command(*args, capture=False, check=True):
    print('+', ' '.join(args), flush=True)
    return subprocess.run(args, cwd=ROOT, text=True, capture_output=capture, check=check)


RELEASE_TARGETS = ('web', 'windows', 'macos', 'linux', 'android', 'ios-simulator', 'ios-device')
DEFAULTS = dict(help_profile='help-none', mcp_profile='mcp-off', deployment='automatic', branch='',
                releases='off', release_targets=['web'], release_visibility='draft', android_signing='unsigned', windows_signing='unsigned', macos_signing='unsigned',
                host_repository='davehorner/gpui-pd', host_ref='')
SETTINGS = 'pages-build.json'


def render(options):
    source = (ROOT / 'scripts/templates/pages.yml').read_text(encoding='utf-8')
    flags = (' --help-profile ' + options['help_profile'] +
             ' --media-profile media-none --mcp-profile ' + options['mcp_profile'])
    source = source.replace('run: python scripts/build.py web', 'run: python scripts/build.py web' + flags)
    branch = options.get('branch', '')
    ref = ("github.ref == 'refs/heads/" + branch + "'") if branch else "github.ref == format('refs/heads/{0}', github.event.repository.default_branch)"
    condition = "github.event_name != 'pull_request' && " + ref
    if options['deployment'] == 'manual': condition = "github.event_name == 'workflow_dispatch' && " + ref
    source = source.replace("github.event_name != 'pull_request' && github.ref == format('refs/heads/{0}', github.event.repository.default_branch)", condition)
    if options['deployment'] == 'artifact':
        source = source.split('\n  deploy:')[0]
        source = source.replace('actions/upload-pages-artifact@v4', 'actions/upload-artifact@v4').replace('          path: web-dist', '          name: patch-app-web\n          path: web-dist')
    return source


def render_release(options):
    if options['releases'] == 'off': return ''
    source = (ROOT / 'scripts/templates/release.yml').read_text(encoding='utf-8')
    runners = {'web':'ubuntu-24.04', 'windows':'windows-2025', 'macos':'macos-26',
               'linux':'ubuntu-24.04', 'android':'ubuntu-24.04', 'ios-simulator':'macos-26', 'ios-device':'macos-26'}
    matrix = [dict(target=t, runner=runners[t], native=t in ('windows','macos','linux')) for t in options['release_targets']]
    values = {'__PUSH__': "  push:\n    tags: ['v*']\n" if options['releases'] == 'tags' else '',
              '__MATRIX__': json.dumps(matrix), '__HELP__': options['help_profile'], '__MCP__': options['mcp_profile'],
              '__HOST_REPOSITORY__': options['host_repository'], '__HOST_REF__': options['host_ref'] or 'main',
              '__VISIBILITY__': options['release_visibility']}
    signing_env = {}
    modes = {'android':options['android_signing'], 'windows':options['windows_signing'], 'macos':options['macos_signing']}
    required = {'android':('ANDROID_KEYSTORE_BASE64','ANDROID_KEYSTORE_PASSWORD','ANDROID_KEY_ALIAS','ANDROID_KEY_PASSWORD'),
                'windows':('WINDOWS_CERTIFICATE_BASE64','WINDOWS_CERTIFICATE_PASSWORD'),
                'macos':('MACOS_CERTIFICATE_BASE64','MACOS_CERTIFICATE_PASSWORD','MACOS_SIGNING_IDENTITY')}
    for target, mode in modes.items():
        if target not in options['release_targets'] or mode == 'unsigned': continue
        signing_env[target.upper() + '_RELEASE_SIGNING'] = mode
        names = required[target] + (('APPLE_ID','APPLE_TEAM_ID','APPLE_APP_SPECIFIC_PASSWORD') if target == 'macos' and mode == 'notarized' else ())
        for name in names:
            signing_env[name] = "${{ matrix.target == '" + target + "' && secrets." + name + " || '' }}"
    signing = '        env:\n' + ''.join('          '+key+': '+value+'\n' for key,value in signing_env.items()) if signing_env else ''
    values['__SIGNING_ENV__'] = signing
    for key,value in values.items(): source = source.replace(key,value)
    return source


def validate(options):
    options = {**DEFAULTS, **options}
    options['help_profile'] = canonical(options['help_profile'])
    if options['mcp_profile'] not in ('mcp-on', 'mcp-off'): raise RuntimeError('MCP must be mcp-on or mcp-off')
    if options['deployment'] not in ('automatic', 'manual', 'artifact'): raise RuntimeError('Invalid deployment mode')
    if options['releases'] not in ('off','tags','manual'): raise RuntimeError('Invalid releases mode')
    if not isinstance(options['release_targets'], list) or not options['release_targets'] or any(t not in RELEASE_TARGETS for t in options['release_targets']) or len(set(options['release_targets'])) != len(options['release_targets']): raise RuntimeError('Select one or more distinct release targets')
    if options['release_visibility'] not in ('draft','published'): raise RuntimeError('Invalid release visibility')
    if options['android_signing'] not in ('unsigned','signed'): raise RuntimeError('Invalid Android signing mode')
    if options['windows_signing'] not in ('unsigned','signed'): raise RuntimeError('Invalid Windows signing mode')
    if options['macos_signing'] not in ('unsigned','signed','notarized'): raise RuntimeError('Invalid macOS signing mode')
    if not re.fullmatch(r'[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+', options['host_repository']): raise RuntimeError('Host repository must be OWNER/NAME')
    if options['host_ref'] and not re.fullmatch(r'[0-9a-fA-F]{40}', options['host_ref']): raise RuntimeError('Native host source must be pinned to a published 40-character commit SHA')
    if options['releases'] != 'off' and any(t in ('windows','macos','linux') for t in options['release_targets']) and not options['host_ref']:
        raise RuntimeError('Native release targets require --host-ref with a compatible published gpui-pd commit SHA')
    branch = options['branch']
    if branch and (not re.fullmatch(r'[A-Za-z0-9_/-]+(?:[.][A-Za-z0-9_/-]+)*', branch) or '..' in branch or branch.endswith('/') or '//' in branch):
        raise RuntimeError('Use a simple branch name (letters, numbers, /, _, - or .)')
    return options


def generate(options=None):
    destination = ROOT / '.github/workflows/pages.yml'
    settings = ROOT / SETTINGS
    options = validate(options or (json.loads(settings.read_text()) if settings.exists() else DEFAULTS))
    previous = validate(json.loads(settings.read_text())) if settings.exists() else DEFAULTS
    expected = render(options)
    original = (ROOT / 'scripts/templates/pages.yml').read_text(encoding='utf-8')
    if destination.exists() and destination.read_text(encoding='utf-8') not in (expected, render(previous), original):
        raise RuntimeError('Existing .github/workflows/pages.yml was customized; merge it manually. No workflow overwritten.')
    release_path = ROOT / '.github/workflows/release.yml'
    release_source = render_release(options)
    previous_release = render_release(previous)
    if release_path.exists() and release_path.read_text(encoding='utf-8') not in (release_source, previous_release):
        raise RuntimeError('Existing release.yml was customized; merge it manually. No workflows overwritten.')
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_text(expected, encoding='utf-8')
    if release_source: release_path.write_text(release_source, encoding='utf-8')
    elif release_path.exists(): release_path.unlink()  # Only a recognized managed workflow reaches this point.
    settings.write_text(json.dumps(options, indent=2) + '\n', encoding='utf-8')
    print(f'Generated {destination}')
    return options


def choose(prompt, values, default):
    print(prompt)
    for i, value in enumerate(values, 1): print(f'  {i}. {value}')
    while True:
        answer = input(f'Choice [{values.index(default)+1}]: ').strip()
        if not answer: return default
        if answer in values: return answer
        if answer.isdigit() and 1 <= int(answer) <= len(values): return values[int(answer)-1]
        print('Choose a listed name or number.')


def questionnaire(options):
    print('GitHub Pages builds use the committed optimized WASM runtime; no npm/Rust build.')
    print('GStreamer is native-only, so Pages always uses media-none.')
    print('Help adds documentation and samples, not missing DSP implementations; help-all adds about 28 MiB unpacked.')
    options['help_profile'] = choose('Help to include:', list(PROFILES), options['help_profile'])
    options['mcp_profile'] = choose('Allow browser MCP control?', ['mcp-off', 'mcp-on'], options['mcp_profile'])
    print('automatic: deploy default/selected branch pushes; manual: deploy only Run workflow; artifact: build/download only.')
    options['deployment'] = choose('Deployment:', ['automatic', 'manual', 'artifact'], options['deployment'])
    options['branch'] = input(f"Deploy branch [{options['branch'] or 'repository default'}]: ").strip() or options['branch']
    print('Release triggers: tags = version-tag pushes; manual = Run workflow with an existing version tag.')
    options['releases'] = choose('GitHub Release files:', ['off', 'tags', 'manual'], options['releases'])
    if options['releases'] != 'off':
        print('Targets: ' + ', '.join(RELEASE_TARGETS))
        print('Choose comma-separated names or all. iOS outputs are unsigned .app ZIPs, not installable IPAs.')
        while True:
            answer = input('Release targets [' + ','.join(options['release_targets']) + ']: ').strip()
            targets = list(RELEASE_TARGETS) if answer == 'all' else [t.strip() for t in answer.split(',')] if answer else options['release_targets']
            if targets and all(t in RELEASE_TARGETS for t in targets) and len(set(targets)) == len(targets): break
            print('Choose distinct names from the target list.')
        options['release_targets'] = targets
        options['release_visibility'] = choose('Release visibility:', ['draft','published'], options['release_visibility'])
        print('All downloads get verified Sigstore signatures and SHA-256 checksums. Platform signing is selected separately; iOS remains unsigned.')
        if 'android' in targets:
            options['android_signing'] = choose('Android installation signing (signed requires keystore secrets):', ['unsigned','signed'], options['android_signing'])
        if 'windows' in targets:
            options['windows_signing'] = choose('Windows Authenticode (signed requires certificate secrets):', ['unsigned','signed'], options['windows_signing'])
        if 'macos' in targets:
            options['macos_signing'] = choose('macOS Developer ID (notarized also submits to Apple and staples the ticket):', ['unsigned','signed','notarized'], options['macos_signing'])
        if any(t in ('windows','macos','linux') for t in targets):
            print('Native CI needs a published gpui-pd source commit with the required shell features. Local/unpushed changes cannot be fetched by CI.')
            options['host_repository'] = input('Host repository [' + options['host_repository'] + ']: ').strip() or options['host_repository']
            options['host_ref'] = input('Published host commit SHA [' + options['host_ref'] + ']: ').strip() or options['host_ref']
    return validate(options)


def setup(repo, create):
    if not re.fullmatch(r'[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+', repo):
        raise RuntimeError('Repository must be OWNER/NAME')
    command('gh', 'auth', 'status')
    exists = command('gh', 'repo', 'view', repo, '--json', 'nameWithOwner', capture=True, check=False)
    if exists.returncode:
        if not create:
            raise RuntimeError('Cannot access repository. Create it yourself or pass create=true '
                               'to create a PUBLIC repository; also check your gh login.')
        command('gh', 'repo', 'create', repo, '--public',
                '--description', 'Pure Data patch app powered by GPUI')
    if not (ROOT / '.git').exists():
        command('git', 'init', '-b', 'main')
    origin = command('git', 'remote', 'get-url', 'origin', capture=True, check=False)
    expected = 'https://github.com/' + repo + '.git'
    if origin.returncode:
        command('git', 'remote', 'add', 'origin', expected)
    else:
        value = origin.stdout.strip()
        normalized = value.replace('git@github.com:', 'https://github.com/').removesuffix('.git').rstrip('/')
        if normalized.lower() != ('https://github.com/' + repo).lower():
            raise RuntimeError(f'Existing origin {value!r} does not match {repo}; not changing it')
    pages = command('gh', 'api', f'repos/{repo}/pages', capture=True, check=False)
    if pages.returncode:
        # A missing Pages site is expected; distinguish it from authentication
        # or permission failures before attempting setup.
        if '404' not in pages.stderr:
            raise RuntimeError(pages.stderr.strip() or 'Unable to query Pages')
        command('gh', 'api', '--method', 'POST', f'repos/{repo}/pages', '-f', 'build_type=workflow')
    else:
        if json.loads(pages.stdout).get('build_type') != 'workflow':
            command('gh', 'api', '--method', 'PUT', f'repos/{repo}/pages', '-f', 'build_type=workflow')
    print(f'GitHub Pages configured: https://github.com/{repo}/settings/pages')
    print('Review the files, then explicitly commit and push to deploy. No commit or push was performed.')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--repo', default='')
    parser.add_argument('--create', choices=['true', 'false'], default='false')
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument('--interactive', action='store_true')
    mode.add_argument('--non-interactive', action='store_true')
    parser.add_argument('--help-profile', choices=list(PROFILES))
    parser.add_argument('--mcp-profile', choices=['mcp-off', 'mcp-on'])
    parser.add_argument('--deployment', choices=['automatic', 'manual', 'artifact'])
    parser.add_argument('--branch')
    parser.add_argument('--releases', choices=['off','tags','manual'])
    parser.add_argument('--release-targets', type=lambda value: list(RELEASE_TARGETS) if value == 'all' else value.split(','))
    parser.add_argument('--release-visibility', choices=['draft','published'])
    parser.add_argument('--android-signing', choices=['unsigned','signed'])
    parser.add_argument('--windows-signing', choices=['unsigned','signed'])
    parser.add_argument('--macos-signing', choices=['unsigned','signed','notarized'])
    parser.add_argument('--host-repository')
    parser.add_argument('--host-ref')
    args = parser.parse_args()
    settings = ROOT / SETTINGS
    options = validate(json.loads(settings.read_text()) if settings.exists() else DEFAULTS)
    for key in DEFAULTS:
        value = getattr(args, key)
        if value is not None: options[key] = value
    interactive = args.interactive or (sys.stdin.isatty() and not args.non_interactive)
    if interactive: options = questionnaire(options)
    options = validate(options)
    repo, create = args.repo, args.create == 'true'
    if interactive and options['deployment'] != 'artifact' and not repo:
        action = choose('Repository setup (never commits or pushes):', ['local workflow only', 'configure existing repository', 'create PUBLIC repository'], 'local workflow only')
        if action != 'local workflow only':
            repo = input('GitHub OWNER/REPO: ').strip()
            if not repo: raise RuntimeError('Repository required for selected setup')
            create = action == 'create PUBLIC repository'
    if create and not repo: raise RuntimeError('Provide OWNER/REPO when create=true')
    if repo and options['deployment'] == 'artifact': raise RuntimeError('Artifact-only builds do not configure GitHub Pages; omit --repo')
    print('Build settings:', json.dumps(options))
    # Optional help must be available on clean CI, without an adjacent checkout.
    if options['help_profile'] != 'help-none':
        import os
        previous = os.environ.pop('PD_HELP_PROFILE', None)
        try:
            config = json.loads((ROOT / 'pd-app.json').read_text(encoding='utf-8'))
            config['help'] = options['help_profile']
            pack = ROOT / 'help-packs' / (options['help_profile'] + '.zip')
            if pack.exists():
                from help_profiles import collect
                collect(ROOT, config)  # Validate existing offline pack and its hashes.
            else:
                print('Creating CI help source pack:', export_pack(ROOT, config))
        finally:
            if previous is not None: os.environ['PD_HELP_PROFILE'] = previous
    generate(options)
    if repo: setup(repo, create)
    else: print('Local generation only. Review and commit the workflow, pages-build.json and matching help pack; push explicitly when ready.')


if __name__ == '__main__':
    try:
        main()
    except (RuntimeError, OSError, subprocess.CalledProcessError) as error:
        sys.exit(str(error))
