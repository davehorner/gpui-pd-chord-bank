"""Optional upstream help assets; never modifies patch/ or engine features."""
from pathlib import Path
import gzip, hashlib, io, json, os, shutil, zipfile, re
PROFILES = {'help-none': (), 'help-vanilla': ('vanilla',), 'help-else': ('else',),
 'help-cyclone': ('cyclone',), 'help-vanilla-else': ('vanilla','else'),
 'help-vanilla-cyclone': ('vanilla','cyclone'), 'help-else-cyclone': ('else','cyclone'),
 'help-all': ('vanilla','else','cyclone')}
def canonical(name):
    if isinstance(name,str):
        value=name if name.startswith('help-') else 'help-'+name
        if value in PROFILES:return value
    raise RuntimeError('Unknown help profile: '+str(name))
def profile(config):
    value=os.environ.get('PD_HELP_PROFILE',config.get('help',{}))
    if isinstance(value,dict):
        if any(k not in ('vanilla','else','cyclone') or not isinstance(v,bool) for k,v in value.items()):raise RuntimeError('help accepts vanilla/else/cyclone boolean switches')
        libraries=tuple(k for k in ('vanilla','else','cyclone') if value.get(k,False))
        return next(k for k,v in PROFILES.items() if v==libraries)
    return canonical(value)

def add_metadata(pd,records,examples):
    ids={e['id'] for e in examples}
    raw=json.loads((pd/'patches/help-metadata.json').read_text(encoding='utf-8'))
    fields=('source_sha256','id','name','filename','library','description','sound_behavior','sound_evidence','native_test','sound_tests','audition_tests','file_dependencies','inventory','interaction_tests')
    entries=[]
    for e in raw['entries']:
        if e['id'] not in ids:continue
        e={k:e.get(k) for k in fields}
        if e['inventory'] is not None:e['inventory']={k:e['inventory'][k] for k in ('node_count','object_count','interactive_control_count','connection_count','subpatch_count','array_count')}
        e['native_test']={k:e['native_test'].get(k) for k in ('status','scope','console_message_count','console_error_count','diagnostics')}
        e['interaction_tests']={p:{k:t.get(k) for k in ('status','controls_exercised','steps_executed')} for p,t in e['interaction_tests'].items()}
        e['sound_tests']={p:{'sound_behavior':t.get('sound_behavior')} for p,t in (e['sound_tests'] or {}).items()}
        keep=('sound_behavior','modified','console_message_count','console_error_count','status','completed','finished_at_ms','elapsed_seconds','audio')
        e['audition_tests']={p:{k:t[k] for k in keep if k in t} for p,t in (e['audition_tests'] or {}).items()}
        if e['file_dependencies'] is not None:
            d=e['file_dependencies'];e['file_dependencies']={k:d[k] for k in ('file_count','direct_file_count','missing_file_count','unbundled_file_count','dynamic_reference_count','output_file_count','dialog_count','files')}
            e['file_dependencies']['files']=[{k:f.get(k) for k in ('reference','kind','usage','status','resolved','direct')} for f in d['files']]
        entries.append(e)
    index=json.loads((pd/'patches/pd-help-search.json').read_text(encoding='utf-8'))
    def searchable(e):
        source=index.get(e['path'],records.get(e['path'],b'').decode('utf-8',errors='replace'))
        source=re.sub(r'(?m)^#A [0-9]+\s[\s\S]*?(?<!\\);\s*','',source)
        return ' '.join(sorted(set(source.lower().split())))
    search={e['path']:searchable(e) for e in examples}
    records['_help/metadata.json']=json.dumps(dict(schema_version=1,entries=entries,search=search),separators=(',',':')).encode('ascii')

def collect(root, config, prefer_pack=True):
    name = profile(config)
    pack = root/'help-packs'/(name+'.zip')
    if prefer_pack and pack.is_file() and name!='help-none':
        with zipfile.ZipFile(pack) as z:
            info=json.loads(z.read('manifest.json'))
            if canonical(info['profile'])!=name: raise RuntimeError('Help pack profile mismatch')
            if info.get('schema_version')!=2:raise RuntimeError('Re-export this help source pack with current tooling')
            records={}
            for path,digest in info['files'].items():
                if Path(path).is_absolute() or '\\' in path or ':' in path or '..' in Path(path).parts: raise RuntimeError('Unsafe help asset path')
                data=z.read('assets/'+path)
                if hashlib.sha256(data).hexdigest()!=digest: raise RuntimeError('Help pack hash mismatch: '+path)
                records[path]=data
            return name,records,info['examples']
    pd = Path(os.environ.get('PD_ROOT', root.parent / 'gpui-pd'))
    records, examples = {}, []
    for lib in PROFILES[name]:
        if lib == 'vanilla':
            manifest = json.loads((pd/'public/library/manifest.json').read_text(encoding='utf-8'))
            examples += json.loads((pd/'patches/pd-help.json').read_text(encoding='utf-8'))
            # Keep the pinned companion set, including extra/ abstractions and audio.
            pack = (pd/'public/library/assets.bin').read_bytes()
            for f in manifest['files']: records[f['path'].removeprefix('/pd/')] = pack[f['offset']:f['offset']+f['length']]
            records['licenses/Pure-Data-BSD.txt'] = (pd/'public/licenses/Pure-Data-BSD.txt').read_bytes()
        else:
            base = pd/'patches/extensions'/lib
            if not base.is_dir(): raise RuntimeError('Help source missing; set PD_ROOT to the reviewed gpui-pd checkout')
            for p in sorted(base.rglob('*')):
                if p.is_file(): records['extensions/'+lib+'/'+p.relative_to(base).as_posix()] = p.read_bytes()
            examples += json.loads((pd/'patches/extensions/catalog.json').read_text(encoding='utf-8'))[lib]
    if records:add_metadata(pd,records,examples)
    return name, records, examples

def stage(root, config):
    name, records, examples = collect(root, config)
    folder = root/'help'/name
    folder.mkdir(parents=True,exist_ok=True)
    for relative, data in records.items():
        p = folder/relative; p.parent.mkdir(parents=True,exist_ok=True)
        if not p.is_file() or p.read_bytes()!=data: p.write_bytes(data)
    index = [{'source':'../help/'+name+'/'+path, 'path':path, 'length':len(data),
              'sha256':hashlib.sha256(data).hexdigest()} for path,data in sorted(records.items())]
    return name, index, examples

def report(root,config):
    rows=[]
    for name in PROFILES:
        selected={**config,'help':name}
        old=os.environ.pop('PD_HELP_PROFILE',None)
        try: _,records,examples=collect(root,selected)
        finally:
            if old is not None: os.environ['PD_HELP_PROFILE']=old
        raw=b''.join(records[k] for k in sorted(records))
        archive=io.BytesIO()
        with zipfile.ZipFile(archive,'w',zipfile.ZIP_DEFLATED,compresslevel=9) as z:
            for path,data in sorted(records.items()): z.writestr(path,data)
        rows.append(dict(help_profile=name,help_patches=len(examples),files=len(records),
                         asset_bytes=len(raw),gzip_asset_bytes=len(gzip.compress(raw,mtime=0)) if records else 0,
                         zip_asset_bytes=len(archive.getvalue()) if records else 0))
    return rows

def export_pack(root,config):
    name,records,examples=collect(root,config,prefer_pack=False)
    if name=='help-none': raise RuntimeError('none needs no help source pack')
    destination=root/'help-packs'/(name+'.zip');destination.parent.mkdir(exist_ok=True)
    info=dict(schema_version=2,profile=name,examples=examples,files={path:hashlib.sha256(data).hexdigest() for path,data in records.items()})
    with zipfile.ZipFile(destination,'w',zipfile.ZIP_DEFLATED,compresslevel=9) as z:
        z.writestr('manifest.json',json.dumps(info,indent=2))
        for path,data in sorted(records.items()):z.writestr('assets/'+path,data)
    return destination
