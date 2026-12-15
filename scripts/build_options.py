"""Effective build choices, separate from help content and DSP extensions."""
import json, os, re
MEDIA = ('media-none','media-gstreamer-system','media-gstreamer-bundled')
MCP = ('mcp-off','mcp-on')
def load_config(root):
    c=json.loads((root/'pd-app.json').read_text(encoding='utf-8'))
    for key in ('fullwindow','fullwindow_controls','fullscreen_controls','document_header_visible'):
        if key in c and type(c[key]) is not bool:raise RuntimeError(key+' must be boolean')
    media=os.environ.get('PD_MEDIA_PROFILE',c.get('media','media-none'))
    if media not in MEDIA:raise RuntimeError('Unknown media profile: '+str(media))
    c['media']=media
    extensions=c.get('engine_extensions',['else'])
    if not isinstance(extensions,list) or any(e not in ('else','cyclone') for e in extensions):raise RuntimeError('engine_extensions accepts a list of else/cyclone')
    c['engine_extensions']=list(extensions)
    if media!='media-none' and 'else' not in extensions:c['engine_extensions'].append('else')
    mode=os.environ.get('PD_MCP_PROFILE')
    if mode not in (None,*MCP):raise RuntimeError('Unknown MCP profile: '+str(mode))
    if mode=='mcp-off':c['mcp']=False
    elif mode=='mcp-on':
        value=c.get('mcp');c['mcp']={**(value if isinstance(value,dict) else {}),'enabled':True,'port':value.get('port',0) if isinstance(value,dict) else 0}
    return c

def mcp_profile(c):
    value=c.get('mcp',False)
    return 'mcp-on' if value is True or isinstance(value,dict) and value.get('enabled',True) else 'mcp-off'

def suffix(c):return c['media']+'-'+mcp_profile(c)

def require_web(c):
    if c['media']!='media-none':raise RuntimeError('GStreamer is native desktop only; use --media-profile media-none for WASM/Android/iPhone')

def description(c,help_profile):
    return dict(schema_version=1,help_profile=help_profile,media_profile=c['media'],mcp_profile=mcp_profile(c),engine_extensions=c.get('engine_extensions',['else']),engine_extensions_scope='native features; web engine capabilities are recorded in runtime/runtime.json')


def app_slug(config):
    """One portable output prefix, derived from the configured display name."""
    value = re.sub(r'[^a-z0-9]+', '-', config['name'].lower()).strip('-')
    if not value: raise RuntimeError('App name must include an ASCII letter or number')
    return value
