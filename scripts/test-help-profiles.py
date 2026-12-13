"""Help is default-on, opt-out only, and never staged into packages."""
import json,os,tempfile,unittest
from pathlib import Path
from unittest.mock import patch
from library import library,prepare
from help_profiles import profile,canonical
class HelpProfiles(unittest.TestCase):
    def test_default_and_opt_out(self):
        with patch.dict(os.environ,{},clear=True):
            self.assertEqual(profile({}),'default')
            self.assertEqual(profile({'help':False}),'help-none')
            self.assertEqual(profile({'help':True}),'default')
            with self.assertRaises(RuntimeError):canonical('unknown')
            with self.assertRaises(RuntimeError):profile({'help':{'vanilla':True}})
    def test_no_staging_or_patch_modification(self):
        for enabled in [True,False]:
            with tempfile.TemporaryDirectory() as tmp,patch.dict(os.environ,{},clear=True):
                root=Path(tmp);(root/'patch').mkdir();(root/'app').mkdir()
                source=b'#N canvas 0 0 300 200 12;\n';(root/'patch/main.pd').write_bytes(source)
                (root/'app/gpui-shell.json').write_text('{}')
                (root/'pd-app.json').write_text(json.dumps(dict(id='test',name='Test',version='1',entry='main.pd',help=enabled)))
                prepare(root);_,_,manifest,data=library(root)
                self.assertEqual(data,source);self.assertEqual(len(manifest['files']),1)
                self.assertEqual(len(manifest['examples']),1);self.assertEqual(manifest['help_enabled'],enabled)
                self.assertFalse((root/'help').exists());self.assertFalse((root/'help-packs').exists())
    def test_native_archives_never_stage_help(self):
        import build,zipfile
        for enabled in [True,False]:
            with tempfile.TemporaryDirectory() as tmp,patch.dict(os.environ,{},clear=True):
                root=Path(tmp);(root/'patch').mkdir();(root/'app').mkdir();(root/'runtime/licenses').mkdir(parents=True)
                (root/'patch/main.pd').write_text('#N canvas 0 0 100 100 12;')
                (root/'app/gpui-shell.json').write_text('{}');(root/'app/main.js').write_text('// test shell')
                (root/'pd-app.json').write_text(json.dumps(dict(id='test',name='Test',version='1',entry='main.pd',help=enabled,media='media-none',mcp=False)))
                binary=root/'fake-host.exe';binary.write_bytes(b'packaging fixture, not executable')
                with patch.object(build,'ROOT',root),patch.object(build,'PD',root/'missing-source'),patch.object(build,'SYSTEM','windows'),patch.object(build,'host',return_value=binary),patch.object(build,'gst_imports',return_value=[]),patch.object(build,'prepare',side_effect=lambda:prepare(root)):
                    build.native('windows')
                archive=next((root/'dist').glob('*.zip'))
                with zipfile.ZipFile(archive) as z:
                    self.assertFalse(any('help' in name.split('/') for name in z.namelist()))
                    generated=next(name for name in z.namelist() if name.endswith('/app/help.generated.js'))
                    self.assertIn(('true' if enabled else 'false').encode(),z.read(generated))
if __name__=='__main__':unittest.main()
