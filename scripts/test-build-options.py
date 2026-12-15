import os, json, tempfile, unittest
from pathlib import Path
from unittest.mock import patch
from build_options import load_config, require_web
class BuildOptions(unittest.TestCase):
 def test_defaults_and_explicit_mcp_off(self):
  with tempfile.TemporaryDirectory() as d:
   root=Path(d);(root/'pd-app.json').write_text(json.dumps({'mcp':{'enabled':True,'port':12}}))
   with patch.dict(os.environ,{'PD_MCP_PROFILE':'mcp-off'},clear=True):
    c=load_config(root);self.assertEqual(c['media'],'media-none');self.assertFalse(c['mcp'])
   self.assertTrue(json.loads((root/'pd-app.json').read_text())['mcp']['enabled'])
 def test_gstreamer_rejected_for_web(self):
  with self.assertRaises(RuntimeError):require_web({'media':'media-gstreamer-system'})
 def test_window_startup_options_reach_the_manifest(self):
  from library import library
  with tempfile.TemporaryDirectory() as d:
   root=Path(d);(root/'patch').mkdir();(root/'patch/main.pd').write_text('#N canvas 0 0 200 200 12;')
   config={'name':'Window test','entry':'main.pd','fullwindow':True,'fullwindow_controls':True,'document_header_visible':False}
   (root/'pd-app.json').write_text(json.dumps(config))
   with patch.dict(os.environ,{},clear=True):
    _,_,manifest,_=library(root)
   for key in ('fullwindow','fullwindow_controls','document_header_visible'):self.assertEqual(manifest[key],config[key])
 def test_window_options_reject_non_booleans(self):
  with tempfile.TemporaryDirectory() as d:
   root=Path(d)
   for key in ('fullwindow','fullwindow_controls','document_header_visible'):
    (root/'pd-app.json').write_text(json.dumps({key:'false'}))
    with self.assertRaisesRegex(RuntimeError,key+' must be boolean'):load_config(root)
if __name__=='__main__':unittest.main()
