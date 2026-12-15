"""Test companion discovery and GitHub setup without network calls."""
from pathlib import Path
import importlib.util
import json
import subprocess
import tempfile
import unittest
from unittest.mock import patch
from library import library, prepare
from build import mcp_options

spec = importlib.util.spec_from_file_location('pages', Path(__file__).with_name('github-pages.py'))
pages = importlib.util.module_from_spec(spec)
spec.loader.exec_module(pages)


class TemplateTests(unittest.TestCase):
    def test_configurable_patch_dir_and_catalog(self):
        with tempfile.TemporaryDirectory() as temporary:
            root=Path(temporary);(root/'Examples/Part.One/Nested').mkdir(parents=True);(root/'app').mkdir()
            original=b'#N canvas 0 0 100 100 12;\n'
            (root/'Examples/Part.One/Nested/lesson.pd').write_bytes(original)
            (root/'Examples/voice.pd').write_bytes(original)
            (root/'Examples/sample.wav').write_bytes(b'RIFFsample')
            config=dict(id='org.example.tutorial',name='Tutorial',version='0.1.0',patch_dir='Examples',entry='Part.One/Nested/lesson.pd',catalog_all_patches=True,companion_aliases={'Part.One/Nested/sample.mp3':'sample.wav'})
            (root/'pd-app.json').write_text(json.dumps(config));(root/'app/gpui-shell.json').write_text('{}')
            _,paths,manifest,data=library(root);self.assertEqual(len(manifest['examples']),2)
            self.assertEqual(manifest['examples'][0]['path'],'app/Part.One/Nested/lesson.pd')
            self.assertEqual(manifest['examples'][0]['category'],'Tutorial / Part.One / Nested')
            alias=next(f for f in manifest['files'] if f['path'].endswith('sample.mp3'))
            self.assertEqual(data[alias['offset']:alias['offset']+alias['length']],b'RIFFsample')
            prepare(root);shell=json.loads((root/'app/gpui-shell.json').read_text())
            self.assertEqual(shell['capabilities']['fs']['read'],['${pluginDir}/../Examples'])
            self.assertEqual((root/'Examples/Part.One/Nested/lesson.pd').read_bytes(),original)
            config['patch_dir']=str(root/'Examples');(root/'pd-app.json').write_text(json.dumps(config));self.assertEqual(len(library(root)[2]['examples']),2)


    def test_assists_are_embedded_and_available_without_mcp(self):
        with tempfile.TemporaryDirectory() as temporary:
            root=Path(temporary);(root/'patch').mkdir()
            (root/'patch/main.pd').write_text('#N canvas 0 0 100 100 12;')
            recording=json.dumps({'format':'gpui-pd-assist','version':1,'events':[]}).encode()
            (root/'patch/tour.assist.json').write_bytes(recording)
            config=dict(id='org.example.app',name='App',entry='main.pd',mcp=False,assists=[dict(id='tour',title='Full tour',file='tour.assist.json')])
            (root/'pd-app.json').write_text(json.dumps(config))
            _,_,manifest,data=library(root)
            self.assertFalse(manifest['mcp_enabled'])
            self.assertEqual(manifest['assists'],config['assists'])
            asset=next(f for f in manifest['files'] if f['path'].endswith('tour.assist.json'))
            self.assertEqual(data[asset['offset']:asset['offset']+asset['length']],recording)
            config['exclude']=['*.assist.json'];(root/'pd-app.json').write_text(json.dumps(config))
            with self.assertRaisesRegex(RuntimeError,'Assist file'):library(root)

    def test_mcp_options_validate_local_startup(self):
        self.assertEqual(mcp_options({"mcp": True}), (True, 0))
        self.assertEqual(mcp_options({"mcp": {"enabled": True, "port": 8765}}), (True, 8765))
        self.assertEqual(mcp_options({}), (False, 0))
        for value in [1, {"port": -1}, {"port": 65536}, {"port": True}, {"enabled": "yes"}]:
            with self.assertRaises(RuntimeError): mcp_options({"mcp": value})

    def test_nested_companions_and_original_bytes(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            (root / 'patch/voices').mkdir(parents=True)
            (root / 'patch/samples').mkdir()
            (root / 'app').mkdir()
            source = b'#N canvas 0 0 100 100 12;\n#X obj 10 10 clone -s 1 pad 12;\n'
            (root / 'patch/song.pd').write_bytes(source)
            (root / 'patch/voices/voice.pd').write_bytes(b'#N canvas 0 0 100 100 12;')
            (root / 'patch/samples/kick drum.wav').write_bytes(b'companion audio')
            (root / 'patch/.hidden').write_bytes(b'private')
            config = dict(id='com.example.test', name='Test', version='1.0.0',
                          entry='song.pd', exclude=[], description='Test instrument')
            (root / 'pd-app.json').write_text(json.dumps(config))
            (root / 'app/gpui-shell.json').write_text('{}')
            _, files, manifest, data = library(root)
            self.assertEqual(files, ['samples/kick drum.wav', 'song.pd', 'voices/voice.pd'])
            self.assertIn(source, data)
            self.assertEqual((root / 'patch/song.pd').read_bytes(), source)
            self.assertEqual(manifest['examples'][0]['path'], 'app/song.pd')
            self.assertEqual(manifest['examples'][0]['description'], 'Test instrument')
            prepare(root)
            self.assertEqual(json.loads((root / 'app/gpui-shell.json').read_text())['name'], 'Test')
            config['entry'] = '../outside.pd'
            (root / 'pd-app.json').write_text(json.dumps(config))
            with self.assertRaises(RuntimeError): library(root)

    def test_generation_is_offline_idempotent_and_preserves_custom_workflow(self):
        with tempfile.TemporaryDirectory() as temporary, patch.object(pages, 'ROOT', Path(temporary)):
            root = Path(temporary)
            (root / 'scripts/templates').mkdir(parents=True)
            (root / 'scripts/templates/pages.yml').write_text('name: Pages\n')
            with patch.object(pages, 'command', side_effect=AssertionError('Unexpected command')):
                pages.generate()
                pages.generate()
                target = root / '.github/workflows/pages.yml'
                target.write_text('custom')
                with self.assertRaises(RuntimeError): pages.generate()
                self.assertEqual(target.read_text(), 'custom')

    def test_pages_build_flags_and_deployment_modes(self):
        with patch.object(pages, 'ROOT', Path(__file__).resolve().parent.parent):
            options = pages.validate(dict(help_profile='default', mcp_profile='mcp-off', deployment='manual', branch='release/site'))
            source = pages.render(options)
            self.assertIn('--help-profile default --media-profile media-none --mcp-profile mcp-off', source)
            self.assertIn("github.event_name == 'workflow_dispatch' && github.ref == 'refs/heads/release/site'", source)
            source = pages.render({**options, 'deployment': 'artifact'})
            self.assertNotIn('  deploy:', source)
            self.assertIn('actions/upload-artifact@', source)
            self.assertNotIn('actions/deploy-pages@', source)
        for branch in ("main' || true", '../main', 'main//x'):
            with self.assertRaises(RuntimeError): pages.validate(dict(branch=branch))

    def test_pages_saved_settings_regenerate_but_custom_edits_survive(self):
        template = (Path(__file__).resolve().parent / 'templates/pages.yml').read_text()
        with tempfile.TemporaryDirectory() as temporary, patch.object(pages, 'ROOT', Path(temporary)):
            root = Path(temporary)
            (root / 'scripts/templates').mkdir(parents=True)
            (root / 'scripts/templates/pages.yml').write_text(template)
            pages.generate()
            pages.generate(dict(deployment='manual', help_profile='default'))
            self.assertEqual(json.loads((root / pages.SETTINGS).read_text())['deployment'], 'manual')
            target = root / '.github/workflows/pages.yml'
            target.write_text(target.read_text() + '\n# custom change\n')
            with self.assertRaises(RuntimeError): pages.generate(dict(deployment='artifact'))
            self.assertIn('# custom change', target.read_text())

    def test_pages_questionnaire_selects_build_and_deploy(self):
        with patch('builtins.input', side_effect=['1', '1', '2', 'release/site', '1']):
            selected = pages.questionnaire(dict(pages.DEFAULTS))
        self.assertEqual(selected, {**pages.DEFAULTS, **dict(help_profile='default', mcp_profile='mcp-off', deployment='manual', branch='release/site')})

    def test_pages_unattended_help_uses_explicit_profile_without_editing_app_config(self):
        with tempfile.TemporaryDirectory() as temporary, patch.object(pages, 'ROOT', Path(temporary)):
            root = Path(temporary)
            (root / 'pd-app.json').write_text('{"help":"help-none"}')
            with patch('sys.argv', ['github-pages.py', '--non-interactive', '--help-profile', 'default', '--deployment', 'artifact']), patch.object(pages, 'generate') as generate, patch.object(pages, 'setup') as setup:
                pages.main()
                self.assertEqual(generate.call_args.args[0]['help_profile'], 'default')
                self.assertEqual(generate.call_args.args[0]['deployment'], 'artifact')
                setup.assert_not_called()
            self.assertEqual(json.loads((root / 'pd-app.json').read_text())['help'], 'help-none')

    def test_app_name_is_configured_once_and_propagates_to_web_and_ios(self):
        from build_options import app_slug
        import build
        package_spec=importlib.util.spec_from_file_location('package_name_test',Path(__file__).with_name('package-web.py'))
        package=importlib.util.module_from_spec(package_spec);package_spec.loader.exec_module(package)
        with tempfile.TemporaryDirectory() as temporary:
            root=Path(temporary)
            for folder in ('runtime/web/engine','runtime/web/wasm','runtime/extra','runtime/licenses','web'):(root/folder).mkdir(parents=True,exist_ok=True)
            for filename in ('web/engine/pd-engine.wasm','web/engine/pd-engine.js','web/pd-worklet.js','web/wasm/gpui_pd_bg.wasm','extra/rev3~.pd'):(root/'runtime'/filename).write_bytes(b'fixture')
            (root/'runtime/help-release.json').write_text('{}')
            (root/'runtime/runtime.json').write_text('{"files":{},"extensions":[]}')
            (root/'web/index.html').write_text('<title>{{APP_NAME}}</title><div>Loading {{APP_NAME}}...</div>')
            (root/'web/main.js').write_text('// fixture')
            for name in ('First App', 'Second & New App'):
                config=dict(name=name,version='1.2.3',id='org.example.stable',media='media-none',mcp=False)
                manifest=dict(files=[],help_profile='help-none',window_title=name)
                with patch.object(package,'prepare'),patch.object(package,'library',return_value=(config,[],manifest,b'')):
                    package.package(root)
                text=(root/'web-dist/index.html').read_text()
                self.assertNotIn('{{APP_NAME}}',text)
                self.assertIn('Loading '+name.replace('&','&amp;'),text)
                self.assertEqual(json.loads((root/'web-dist/library/manifest.json').read_text())['window_title'],name)
            self.assertEqual(app_slug(config),'second-new-app')
            with patch.object(build,'SYSTEM','macos'),patch.object(build,'ROOT',root),patch.object(build,'web'),patch.object(build,'prepare',return_value=(config,[])),patch.object(build,'run') as run:
                build.ios(True)
            args=run.call_args.args
            self.assertIn('PRODUCT_NAME=Second & New App',args)
            self.assertIn('INFOPLIST_KEY_CFBundleDisplayName=Second & New App',args)
            self.assertIn('PRODUCT_BUNDLE_IDENTIFIER=org.example.stable',args)
            self.assertIn('PatchApp',args)

    def check_setup(self, origin):
        calls = []
        def fake(*args, **kwargs):
            calls.append(args)
            if args[:3] == ('git', 'remote', 'get-url'):
                return subprocess.CompletedProcess(args, 0, stdout=origin, stderr='')
            if args == ('gh', 'api', 'repos/example/app/pages'):
                return subprocess.CompletedProcess(args, 1, stdout='', stderr='HTTP 404')
            return subprocess.CompletedProcess(args, 0, stdout='{}', stderr='')
        with tempfile.TemporaryDirectory() as temporary, patch.object(pages, 'ROOT', Path(temporary)):
            (Path(temporary) / '.git').mkdir()
            with patch.object(pages, 'command', side_effect=fake):
                if origin.endswith('other.git'):
                    with self.assertRaises(RuntimeError): pages.setup('example/app', False)
                else: pages.setup('example/app', False)
        self.assertFalse(any('push' in c or 'commit' in c or 'set-url' in c for c in calls))
        return calls

    def test_wrong_origin_is_never_replaced(self):
        calls = self.check_setup('https://github.com/someone/other.git')
        self.assertFalse(any('POST' in c for c in calls))

    def test_existing_repository_enables_pages_without_publishing(self):
        calls = self.check_setup('git@github.com:example/app.git')
        self.assertIn(('gh', 'api', '--method', 'POST', 'repos/example/app/pages', '-f', 'build_type=workflow'), calls)


if __name__ == '__main__': unittest.main()
