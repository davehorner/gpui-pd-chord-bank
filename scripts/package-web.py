"""Package patch assets with the shared, prebuilt GPUI/Pd WASM runtime."""
from pathlib import Path
import html
import json
import shutil
import hashlib
import re
from library import ROOT, library, prepare
from build_options import description


def package(root=ROOT):
    runtime = root / 'runtime'
    site = root / 'web-dist'
    required = ['web/engine/pd-engine.wasm', 'web/wasm/gpui_pd_bg.wasm',
                'extra/rev3~.pd', 'help-release.json', 'runtime.json']
    for name in required:
        if not (runtime / name).is_file():
            raise RuntimeError(f'Missing runtime/{name}; run just refresh-web-runtime first')
    provenance = json.loads((runtime / 'runtime.json').read_text(encoding='utf-8'))
    for name, digest in provenance['files'].items():
        path = (runtime / name).resolve()
        if not path.is_relative_to(runtime.resolve()):
            raise RuntimeError('Unsafe runtime manifest path')
        if hashlib.sha256(path.read_bytes()).hexdigest() != digest:
            raise RuntimeError(f'Runtime integrity check failed: {name}')
    prepare(root)
    config, _, manifest, data = library(root)
    extra = (runtime / 'extra/rev3~.pd').read_bytes()
    manifest['files'].append(dict(path='/pd/extra/rev3~.pd', offset=len(data), length=len(extra)))
    data += extra
    shutil.copytree(runtime / 'web', site / 'web', dirs_exist_ok=True)
    shutil.copytree(runtime / 'licenses', site / 'licenses', dirs_exist_ok=True)
    for name in ['main.js', 'index.html']:
        source = root / 'web' / name
        destination = site / 'web/main.js' if name.endswith('.js') else site / name
        text = source.read_text(encoding='utf-8')
        if name == 'index.html':
            text = text.replace('{{APP_NAME}}', html.escape(config['name']))
        destination.write_text(text, encoding='utf-8')
    (site / 'library').mkdir(exist_ok=True)
    (site / 'library/manifest.json').write_text(json.dumps(manifest, indent=2), encoding='utf-8')
    (site / 'library/assets.bin').write_bytes(data)
    (site / 'runtime.json').write_bytes((runtime / 'runtime.json').read_bytes())
    (site / 'help-release.json').write_bytes((runtime / 'help-release.json').read_bytes())
    options=description(config,manifest['help_profile']);options['wasm_runtime_extensions']=provenance.get('extensions',[])
    (site/'build-options.json').write_text(json.dumps(options,indent=2)+'\n')
    engine_version=hashlib.sha256((site/'web/engine/pd-engine.js').read_bytes()).hexdigest()[:16]
    worklet=site/'web/pd-worklet.js'
    worklet.write_text(re.sub(r"from './engine/pd-engine\.js(?:\?[^']*)?'",f"from './engine/pd-engine.js?v={engine_version}'",worklet.read_text(encoding='utf-8')),encoding='utf-8')
    assets=[]
    for name in ['web/engine/pd-engine.wasm','web/wasm/gpui_pd_bg.wasm']:
        content=(site/name).read_bytes();assets.append(dict(file=name,bytes=len(content),sha256=hashlib.sha256(content).hexdigest()))
    (site/'build-info.json').write_text(json.dumps(dict(assets=assets,source=provenance),indent=2),encoding='utf-8')
    (site / '.nojekyll').touch()
    print(f'{site}: {len(manifest["files"])} files, {len(data):,} patch bytes')


if __name__ == '__main__':
    package()
