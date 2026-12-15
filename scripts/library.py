"""Shared, configurable patch discovery for native and WASM shell apps."""
from pathlib import Path
import fnmatch, hashlib, json, os
from help_profiles import profile
from build_options import load_config, mcp_profile

ROOT=Path(__file__).resolve().parent.parent

def patch_directory(root,config):
    value=config.get('patch_dir','patch')
    if not isinstance(value,str) or not value.strip():raise RuntimeError('patch_dir must be a nonempty directory path')
    folder=Path(value)
    folder=(root/folder).resolve() if not folder.is_absolute() else folder.resolve()
    if not folder.is_dir():raise RuntimeError(f'patch_dir does not exist: {folder}')
    return folder

def library(root=ROOT):
    config=load_config(root);folder=patch_directory(root,config);paths=[]
    for path in sorted(folder.rglob('*')):
        if path.is_symlink():raise RuntimeError(f'Patch symlinks are not supported: {path}')
        if not path.is_file():continue
        relative=path.relative_to(folder).as_posix()
        if any(part.startswith('.') for part in path.relative_to(folder).parts):continue
        if any(fnmatch.fnmatchcase(relative,p) for p in config.get('exclude',[])):continue
        paths.append(relative)
    entry=config['entry']
    if entry not in paths or not entry.endswith('.pd'):raise RuntimeError(f'Entry {entry!r} must be a .pd file inside patch_dir and not excluded')
    if any('\\' in p or ':' in p for p in paths):raise RuntimeError('Use portable patch filenames without backslashes or colons')
    data=bytearray();files=[]
    for name in paths:
        content=(folder/name).read_bytes()
        files.append(dict(path='/pd/app/'+name,offset=len(data),length=len(content),sha256=hashlib.sha256(content).hexdigest()));data.extend(content)
    if len(data)>32*1024*1024:raise RuntimeError('Patch assets exceed the shell library limit of 32 MiB')
    aliases=config.get('companion_aliases',{})
    if not isinstance(aliases,dict):raise RuntimeError('companion_aliases must map relative alias names to existing files')
    for alias,target in aliases.items():
        if not isinstance(alias,str) or not alias or Path(alias).is_absolute() or '..' in Path(alias).parts or '\\' in alias or ':' in alias:raise RuntimeError('Invalid companion alias')
        if not isinstance(target,str):raise RuntimeError('Companion alias source must be a relative filename')
        original=next((f for f in files if f['path']=='/pd/app/'+target),None)
        if original is None:raise RuntimeError(f'Companion alias source missing: {target}')
        if alias in paths:raise RuntimeError(f'Companion alias would replace an existing file: {alias}')
        files.append({**original,'path':'/pd/app/'+alias})
    selected=[entry]+[name for name in paths if name.endswith('.pd') and name!=entry] if config.get('catalog_all_patches',False) else [entry]
    examples=[]
    for name in selected:
        nested=name.rsplit('/',1)[0].replace('/',' / ') if '/' in name else ''
        examples.append(dict(id='patch-app/main' if name==entry else 'patch-app/'+name,title=Path(name).name if config.get('catalog_all_patches') else config['name'],category=config.get('catalog_title',config['name'])+(' / '+nested if nested else ''),path='app/'+name,description=config.get('description',''),startup=[]))
    manifest=dict(window_title=config['name'],menu_visible=config.get('menu_visible',False),sidebar_visible=config.get('sidebar_visible',False),canvas_view=config.get('canvas_view','home'),files=files,examples=examples,help_profile=profile(config),help_enabled=profile(config)!='help-none',mcp_enabled=mcp_profile(config)=='mcp-on')
    for key,default in [('fullwindow',False),('fullwindow_controls',True),('fullscreen_controls',False),('document_header_visible',True)]:manifest[key]=config.get(key,default)
    assists=config.get('assists',[])
    if not isinstance(assists,list):raise RuntimeError('assists must be an array')
    ids=set()
    for assist in assists:
        if not isinstance(assist,dict) or set(assist)!={'id','title','file'}:raise RuntimeError('Each assist needs id, title and file')
        if not isinstance(assist['id'],str) or not assist['id'] or assist['id'] in ids:raise RuntimeError('Assist IDs must be unique nonempty strings')
        ids.add(assist['id'])
        if not isinstance(assist['title'],str) or not assist['title'].strip():raise RuntimeError('Assist title must not be empty')
        if assist['file'] not in paths:raise RuntimeError('Assist file must be an included asset inside patch_dir')
        recording=json.loads((folder/assist['file']).read_text(encoding='utf-8-sig'))
        if recording.get('format')!='gpui-pd-assist' or recording.get('version')!=1:raise RuntimeError('Unsupported assist recording')
    manifest['assists']=assists
    if config.get('onload'):
        if config['onload'] not in paths:raise RuntimeError('onload must name a file inside patch_dir')
        manifest['onload_source']=(folder/config['onload']).read_text(encoding='utf-8')
    return config,paths,manifest,bytes(data)

def prepare(root=ROOT):
    config,paths,manifest,_=library(root)
    text='// Generated by scripts/library.py; edit pd-app.json and the configured patch_dir.\n'
    text+='export const config = '+json.dumps(config)+';\nexport const patchFiles = '+json.dumps(paths)+';\n'
    text+='export const manifestConfig = '+json.dumps({k:v for k,v in manifest.items() if k!='files'})+';\n'
    (root/'app/patches.generated.js').write_text(text,encoding='utf-8')
    (root/'app/help.generated.js').write_text('export const helpEnabled = '+json.dumps(manifest['help_enabled'])+';\n',encoding='utf-8')
    path=root/'app/gpui-shell.json';shell=json.loads(path.read_text(encoding='utf-8'))
    for key in ['id','name','version']:shell[key]=config[key]
    try:relative=os.path.relpath(patch_directory(root,config),root/'app').replace('\\','/')
    except ValueError:relative=patch_directory(root,config).as_posix()
    read_root='${pluginDir}/'+relative if not Path(relative).is_absolute() else patch_directory(root,config).as_posix()
    shell.setdefault('capabilities',{}).setdefault('fs',{})['read']=[read_root]
    path.write_text(json.dumps(shell,indent=2)+'\n',encoding='utf-8')
    return config,paths

if __name__=='__main__':print(prepare())
