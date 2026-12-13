"""Help is downloaded at runtime. help-none is the only opt-out."""
import os
PROFILES={'default':('vanilla','else','cyclone'),'help-none':()}
def canonical(name):
    if isinstance(name,str) and name in PROFILES:return name
    raise RuntimeError('Help accepts only default or help-none')
def profile(config):
    value=os.environ.get('PD_HELP_PROFILE',config.get('help',True))
    if isinstance(value,bool):return 'default' if value else 'help-none'
    return canonical(value)
def report(root,config):
    return [dict(help_profile=name,help_patches=0,files=0,asset_bytes=0,gzip_asset_bytes=0,zip_asset_bytes=0,delivery='runtime download' if libraries else 'disabled') for name,libraries in PROFILES.items()]
