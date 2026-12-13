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
if __name__=='__main__':unittest.main()
