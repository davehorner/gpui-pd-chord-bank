"""Build actual artifacts with explicit help, media and MCP axes."""
import argparse,gzip,json,os,platform,zipfile,tarfile
from pathlib import Path
import build
from help_profiles import PROFILES,canonical
from build_options import load_config,description,suffix,MEDIA,MCP,app_slug

def archive_size(path):
    if path.name.endswith('.tar.gz'):
        with tarfile.open(path) as z:expanded=sum(f.size for f in z.getmembers() if f.isfile())
    else:
        with zipfile.ZipFile(path) as z:expanded=sum(f.file_size for f in z.infolist())
    return dict(archive_bytes=path.stat().st_size,expanded_bytes=expanded,archive=path.name)

def web_size(root,name,config):
    site=root/'web-dist';files=sorted(p for p in site.rglob('*') if p.is_file())
    archive=root/'dist'/(app_slug(config)+'-'+config['version']+'-web-wasm32-'+name+'-'+suffix(config)+'.zip');archive.parent.mkdir(exist_ok=True)
    with zipfile.ZipFile(archive,'w',zipfile.ZIP_DEFLATED,compresslevel=9) as z:
        for p in files:z.write(p,p.relative_to(site).as_posix())
    return dict(target='web',**description(config,name),expanded_bytes=sum(p.stat().st_size for p in files),
       gzip_if_served_bytes=sum(len(gzip.compress(p.read_bytes(),mtime=0)) for p in files),archive_bytes=archive.stat().st_size,archive=archive.name,
       ui_wasm_bytes=(site/'web/wasm/gpui_pd_bg.wasm').stat().st_size,engine_wasm_bytes=(site/'web/engine/pd-engine.wasm').stat().st_size)

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--targets',nargs='+',choices=['web','android','native'],default=['web'])
    p.add_argument('--help-profiles','--profiles',nargs='+',default=['help-none','help-vanilla','help-else','help-cyclone','help-vanilla-else','help-vanilla-cyclone','help-else-cyclone','help-all'])
    p.add_argument('--media-profile',choices=MEDIA,default='media-none')
    p.add_argument('--mcp-profile',choices=['config',*MCP],default='config')
    p.add_argument('--append',action='store_true')
    args=p.parse_args();rows=[];root=build.ROOT
    os.environ['PD_MEDIA_PROFILE']=args.media_profile
    if args.mcp_profile!='config':os.environ['PD_MCP_PROFILE']=args.mcp_profile
    if args.media_profile!='media-none' and any(t!='native' for t in args.targets):p.error('GStreamer profiles are native desktop only')
    config=load_config(root);existing=root/'dist'/('package-sizes-'+suffix(config)+'.json')
    if args.append and existing.is_file():rows=json.loads(existing.read_text())['measurements']
    for name in map(canonical,args.help_profiles):
        touched=set()
        if any(t in args.targets for t in ['web','android']):touched.add('web')
        if 'android' in args.targets:touched.update(['android-apk','android-aab'])
        if 'native' in args.targets:touched.add(build.SYSTEM)
        rows=[row for row in rows if not (row['help_profile']==name and row['target'] in touched)]
        os.environ['PD_HELP_PROFILE']=name;config=load_config(root)
        if 'android' in args.targets:build.android(release=True)
        elif 'web' in args.targets:build.web()
        if any(t in args.targets for t in ['web','android']):rows.append(web_size(root,name,config))
        if 'android' in args.targets:
            for artifact in sorted((root/'dist').glob('*-android-'+name+'-'+suffix(config)+'-unsigned.*')):
                rows.append(dict(target='android-'+artifact.suffix[1:],**description(config,name),**archive_size(artifact)))
        if 'native' in args.targets:
            build.native(build.SYSTEM)
            for artifact in sorted((root/'dist').glob(app_slug(config)+'-'+config['version']+'-'+build.SYSTEM+'-*-'+name+'-'+suffix(config)+'.*')):
                rows.append(dict(target=build.SYSTEM,**description(config,name),**archive_size(artifact)))
        report=dict(schema_version=2,platform=platform.platform(),architecture=platform.machine(),measurements=rows)
        (root/'dist').mkdir(exist_ok=True)
        (root/'dist'/('package-sizes-'+suffix(config)+'.json')).write_text(json.dumps(report,indent=2)+'\n')
        (root/'dist/package-sizes.json').write_text(json.dumps(report,indent=2)+'\n')
    print(json.dumps(report,indent=2))
if __name__=='__main__':main()
