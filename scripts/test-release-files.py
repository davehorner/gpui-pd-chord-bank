"""Offline release tests: generated jobs, named bytes, hashes and signing contracts."""
from pathlib import Path
import importlib.util, json, os, tempfile, unittest
from unittest.mock import patch


def module(name, filename):
    spec=importlib.util.spec_from_file_location(name,Path(__file__).with_name(filename))
    result=importlib.util.module_from_spec(spec);spec.loader.exec_module(result);return result

pages=module('pages_release_test','github-pages.py')
release=module('release_test','release-files.py')

class ReleaseTests(unittest.TestCase):
    def test_native_registry_package_does_not_require_local_checkout(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);out=root/'release-files';(root/'dist').mkdir()
            config=dict(name='Test',version='1.2.3',id='org.example.test',media='media-none',mcp=False,help=False)
            (root/'pd-app.json').write_text(json.dumps(config))
            (root/'gpui-pd-version.txt').write_text('0.1.3')
            (root/'dist/test-1.2.3-linux-x86_64-help-none-media-none-mcp-off.tar.gz').write_bytes(b'archive')
            ident=(config,'v1.2.3','a'*40,'test')
            with patch.object(release,'ROOT',root),patch.object(release,'OUT',out),patch.object(release,'identity',return_value=ident),patch.dict(os.environ,{},clear=True),patch.object(release.platform,'machine',return_value='x86_64'):
                release.package('linux')
            options=json.loads((out/'build-linux.json').read_text())['build_options']
            self.assertEqual(options['native_host_source'],'crates.io')
            self.assertEqual(options['native_host_version'],'0.1.3')
            self.assertNotIn('native_host_commit',options)

    def test_all_target_workflow_and_signing_permissions(self):
        options=pages.validate(dict(releases='tags',release_targets=list(pages.RELEASE_TARGETS),host_ref='a'*40,android_signing='signed'))
        source=pages.render_release(options)
        self.assertNotIn('__',source)
        for target in pages.RELEASE_TARGETS:self.assertIn('"target": "'+target+'"',source)
        self.assertIn("tags: ['v*']",source)
        self.assertIn('id-token: write',source)
        self.assertIn("ANDROID_KEYSTORE_BASE64: ${{ matrix.target == 'android' && secrets.ANDROID_KEYSTORE_BASE64 || '' }}",source)
        self.assertIn('python scripts/release-files.py sign',source)
        source=pages.render_release({**options,'releases':'manual','android_signing':'unsigned'})
        self.assertNotIn('  push:',source)
        self.assertNotIn('secrets.ANDROID_KEYSTORE_BASE64',source)
        self.assertEqual(pages.render_release(pages.DEFAULTS),'')
        self.assertEqual(pages.validate(dict(releases='tags',release_targets=['windows']))['release_targets'],['windows'])

    def test_wizard_offers_all_targets(self):
        responses=['1','1','1','','3','all','1','1','1','1','','a'*40]
        with patch('builtins.input',side_effect=responses):
            selected=pages.questionnaire(dict(pages.DEFAULTS))
        self.assertEqual(selected['release_targets'],list(pages.RELEASE_TARGETS))
        self.assertEqual(selected['releases'],'manual')
        self.assertNotIn('host_ref',selected)

    def test_release_tag_and_source_commit_must_agree(self):
        with tempfile.TemporaryDirectory() as d,patch.object(release,'ROOT',Path(d)):
            (Path(d)/'pd-app.json').write_text('{"name":"Test","version":"1.2.3"}')
            with patch.dict(os.environ,{'RELEASE_TAG':'v1.2.2'},clear=True):
                with self.assertRaisesRegex(RuntimeError,'v1.2.3'):release.identity()
            with patch.dict(os.environ,{'RELEASE_TAG':'v1.2.3'},clear=True),patch.object(release.subprocess,'check_output',side_effect=['a'*40,'b'*40]):
                with self.assertRaisesRegex(RuntimeError,'match'):release.identity()

    def test_native_signing_choices_inject_only_selected_secrets(self):
        selected=pages.validate(dict(releases='manual',release_targets=['windows','macos'],host_ref='a'*40,windows_signing='signed',macos_signing='notarized'))
        source=pages.render_release(selected)
        self.assertIn('WINDOWS_RELEASE_SIGNING: signed',source)
        self.assertIn("matrix.target == 'windows' && secrets.WINDOWS_CERTIFICATE_BASE64",source)
        self.assertIn('MACOS_RELEASE_SIGNING: notarized',source)
        self.assertIn("matrix.target == 'macos' && secrets.APPLE_APP_SPECIFIC_PASSWORD",source)
        self.assertNotIn('secrets.ANDROID_KEYSTORE_BASE64',source)
        signed=pages.render_release({**selected,'macos_signing':'signed'})
        self.assertNotIn('secrets.APPLE_APP_SPECIFIC_PASSWORD',signed)
        for choice in ('windows_signing','macos_signing'):
            with self.assertRaises(RuntimeError):pages.validate({choice:'bogus'})

    def test_generated_release_is_managed_and_custom_files_protected(self):
        source=pages.ROOT/'scripts/templates'
        with tempfile.TemporaryDirectory() as d,patch.object(pages,'ROOT',Path(d)):
            root=Path(d);(root/'scripts/templates').mkdir(parents=True)
            for name in ('pages.yml','release.yml'):(root/'scripts/templates'/name).write_bytes((source/name).read_bytes())
            pages.generate(dict(releases='manual',release_targets=['web','android']))
            path=root/'.github/workflows/release.yml'
            self.assertTrue(path.exists())
            pages.generate(dict(releases='off'))
            self.assertFalse(path.exists())
            path.write_text('custom release workflow')
            before=(root/pages.SETTINGS).read_bytes()
            with self.assertRaises(RuntimeError):pages.generate(dict(releases='manual'))
            self.assertEqual(path.read_text(),'custom release workflow')
            self.assertEqual((root/pages.SETTINGS).read_bytes(),before)

    def test_extended_names_inventory_and_tamper_detection(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);out=root/'release-files';(root/'web-dist').mkdir()
            options=dict(help_profile='help-none',media_profile='media-none',mcp_profile='mcp-off')
            (root/'pd-app.json').write_text(json.dumps(dict(name='Test App',version='1.2.3',help='help-none',media='media-none',mcp=False)))
            (root/'web-dist/build-options.json').write_text(json.dumps(options))
            (root/'web-dist/index.html').write_text('test web app')
            (root/'pages-build.json').write_text(json.dumps(dict(release_targets=['web'],help_profile='help-none',mcp_profile='mcp-off')))
            ident=(dict(name='Test App',version='1.2.3'),'v1.2.3','a'*40,'test-app')
            with patch.object(release,'ROOT',root),patch.object(release,'OUT',out),patch.object(release,'identity',return_value=ident),patch.dict(os.environ,{},clear=True):
                release.package('web')
                archive=next(out.glob('*.zip'))
                self.assertEqual(archive.name,'test-app-v1.2.3-shaaaaaaaaaaaaa-web-wasm32-help-none-media-none-mcp-off.zip')
                release.inventory()
                sums=(out/'SHA256SUMS').read_text()
                self.assertIn(archive.name,sums)
                self.assertIn('release-manifest.json',sums)
                # Recheck inventory with corruption, after removing the generated aggregate outputs.
                (out/'release-manifest.json').unlink();(out/'SHA256SUMS').unlink()
                archive.write_bytes(b'corrupt')
                with self.assertRaisesRegex(RuntimeError,'checksum mismatch'):release.inventory()

    def test_android_signing_never_falls_back_when_secrets_missing(self):
        with patch.dict(os.environ,{},clear=True),patch.object(release,'run') as run:
            with self.assertRaisesRegex(RuntimeError,'all four'):release.sign_android(Path('in.apk'),Path('in.aab'),Path('out.apk'),Path('out.aab'))
            run.assert_not_called()

    def test_download_signatures_are_verified_and_required_for_publication(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);out=root/'release-files';out.mkdir();artifact=out/'example.zip';artifact.write_bytes(b'test')
            ident=(dict(name='Test',version='1.0.0'),'v1.0.0','a'*40,'test')
            env=dict(GITHUB_REPOSITORY='example/app',GITHUB_REF='refs/tags/v1.0.0',GITHUB_WORKFLOW_REF='example/app/.github/workflows/release.yml@refs/tags/v1.0.0')
            with patch.object(release,'ROOT',root),patch.object(release,'OUT',out),patch.object(release,'identity',return_value=ident),patch.dict(os.environ,env,clear=True),patch.object(release,'run') as run:
                release.sign()
                self.assertEqual(run.call_args_list[0].args[:2],('cosign','sign-blob'))
                self.assertEqual(run.call_args_list[1].args[:2],('cosign','verify-blob'))
                with self.assertRaisesRegex(RuntimeError,'Every download'):release.publish()
                artifact.with_name(artifact.name+'.sigstore.json').write_text('test bundle')
                release.publish()
                args=run.call_args.args
                self.assertIn('--draft',args);self.assertIn('--verify-tag',args)

if __name__=='__main__':unittest.main()
