"""Help selection, original patch integrity and companion-byte coverage."""
import hashlib, json, os, tempfile, unittest
from pathlib import Path
from unittest.mock import patch
from library import library, prepare
from help_profiles import PROFILES

class HelpProfiles(unittest.TestCase):
    def test_profiles_keep_upstream_companions_and_do_not_modify_patch(self):
        with tempfile.TemporaryDirectory() as temp, patch.dict(os.environ, {'PD_ROOT':str(Path(__file__).resolve().parents[2]/'gpui-pd')}):
            root=Path(temp);(root/'patch').mkdir();(root/'app').mkdir()
            original=b'#N canvas 0 0 300 200 12;\n#X obj 20 20 osc~ 440;\n'
            entry=root/'patch/main.pd';entry.write_bytes(original)
            (root/'app/gpui-shell.json').write_text('{}')
            for name in PROFILES:
                with self.subTest(name=name), patch.dict(os.environ, {'PD_HELP_PROFILE':name}):
                    (root/'pd-app.json').write_text(json.dumps(dict(id='test',name='Test',version='1',entry='main.pd')))
                    prepare(root);_,_,manifest,data=library(root)
                    self.assertEqual(entry.read_bytes(),original)
                    self.assertEqual(manifest['help_profile'],name)
                    extras=manifest['examples'][1:]
                    expected=set(PROFILES[name]);actual={e['category'].split(' / ')[1] for e in extras}
                    self.assertEqual(actual,{'Pure Data' if e=='vanilla' else 'Cyclone' if e=='cyclone' else 'ELSE' for e in expected})
                    for f in manifest['files']:
                        content=data[f['offset']:f['offset']+f['length']]
                        self.assertEqual(hashlib.sha256(content).hexdigest(),f['sha256'])
                    if name=='help-none':self.assertEqual(len(manifest['files']),1)
    def test_independent_vanilla_switch_and_legacy_alias(self):
        from help_profiles import profile
        with patch.dict(os.environ, {}, clear=True):
            self.assertEqual(profile({'help':{'vanilla':True,'else':True,'cyclone':False}}),'help-vanilla-else')
            self.assertEqual(profile({'help':{'vanilla':False,'else':True,'cyclone':True}}),'help-else-cyclone')
            self.assertEqual(profile({'help':'vanilla'}),'help-vanilla')
    def test_invalid_profile_is_rejected(self):
        with tempfile.TemporaryDirectory() as temp, patch.dict(os.environ, {'PD_HELP_PROFILE':'typo'}):
            r=Path(temp);(r/'patch').mkdir();(r/'patch/main.pd').write_text('#N canvas 0 0 1 1 12;')
            (r/'pd-app.json').write_text(json.dumps(dict(entry='main.pd',name='Test')))
            with self.assertRaises(RuntimeError):library(r)
if __name__=='__main__':unittest.main()
