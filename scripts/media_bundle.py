"""Inspect Windows runtime imports and collect an explicit audio-only GST bundle."""
from pathlib import Path
import hashlib,json,os,re,shutil,struct,subprocess
PLUGINS=('coreelements','typefindfunctions','playback','audioconvert','app','audioparsers','wavparse','flac','mpg123','id3demux')
def pe_imports(path):
    data=Path(path).read_bytes()
    if data[:2]!=b'MZ':raise RuntimeError('Expected Windows PE: '+str(path))
    pe=struct.unpack_from('<I',data,0x3c)[0];opt=pe+24
    count=struct.unpack_from('<H',data,pe+6)[0];size=struct.unpack_from('<H',data,pe+20)[0]
    directory=opt+(112 if struct.unpack_from('<H',data,opt)[0]==0x20b else 96)
    sections=[]
    for i in range(count):
        vs,va,rs,rp=struct.unpack_from('<IIII',data,opt+size+i*40+8);sections.append((va,max(vs,rs),rp))
    def offset(rva):
        for va,size,raw in sections:
            if va<=rva<va+size:return raw+rva-va
        raise RuntimeError('Invalid PE RVA')
    def string(rva):
        p=offset(rva);return data[p:data.index(b'\0',p)].decode('ascii')
    rva,_=struct.unpack_from('<II',data,directory+8);result=set()
    if rva:
        pos=offset(rva)
        while any(data[pos:pos+20]):
            result.add(string(struct.unpack_from('<I',data,pos+12)[0]));pos+=20
    return sorted(result,key=str.lower)
def gst_imports(path):return [n for n in pe_imports(path) if 'gstreamer' in n.lower() or n.lower().startswith(('gst','libgst'))]
def sdk_root():
    value=os.environ.get('PD_GSTREAMER_ROOT') or os.environ.get('GSTREAMER_1_0_ROOT_MSVC_X86_64')
    if not value:raise RuntimeError('Set PD_GSTREAMER_ROOT or GSTREAMER_1_0_ROOT_MSVC_X86_64')
    root=Path(value)
    if not (root/'bin/gst-inspect-1.0.exe').is_file():raise RuntimeError('GStreamer Windows SDK not found: '+str(root))
    return root

def configure_sdk(config,system):
    if config['media']=='media-none':return
    if system=='windows':
        root=sdk_root();os.environ['PKG_CONFIG_PATH']=str(root/'lib/pkgconfig')+os.pathsep+os.environ.get('PKG_CONFIG_PATH','')
        os.environ['PATH']=str(root/'bin')+os.pathsep+os.environ.get('PATH','')
    if config['media']=='media-gstreamer-bundled' and system!='windows':raise RuntimeError('Bundled GStreamer collector currently supports Windows; other desktop platforms support media-none or media-gstreamer-system')

def bundle_windows(destination):
    root=sdk_root();plugins=[];binaries={};system=set()
    lookup={p.name.lower():p for p in (root/'bin').glob('*.dll')}
    def add(path,target):
        if target in binaries:return
        binaries[target]=path
        for name in pe_imports(path):
            key=name.lower()
            if key in lookup:add(lookup[key],name)
            elif key.startswith(('api-ms-win-','ext-ms-win-')) or (Path(os.environ.get('SystemRoot','C:/Windows'))/'System32'/name).is_file():system.add(name)
            else:raise RuntimeError('Unresolved GStreamer DLL dependency '+name+' from '+str(path))
    for name in PLUGINS:
        result=subprocess.run([str(root/'bin/gst-inspect-1.0.exe'),name],text=True,encoding='utf-8',errors='replace',capture_output=True,check=True,timeout=30)
        text=result.stdout
        def field(label):
            match=re.search(r'^\s*'+re.escape(label)+r'\s{2,}(.+)$',text,re.M)
            if not match:raise RuntimeError('Missing plugin '+label+': '+name)
            return match.group(1).strip()
        license=field('License')
        if any(part.startswith(('GPL','AGPL')) for part in re.split(r'[^A-Za-z0-9]+',license)):raise RuntimeError('Refusing GPL/AGPL plugin: '+name)
        file=Path(field('Filename')).resolve()
        if not file.is_relative_to(root.resolve()):raise RuntimeError('Plugin resolved outside the selected SDK: '+str(file))
        target='gstreamer/plugins/'+file.name
        add(file,target);plugins.append(dict(name=name,license=license,version=field('Version'),file=target))
    for name in ('gstreamer-1.0-0.dll',):
        if name.lower() not in lookup:raise RuntimeError('Missing core runtime DLL: '+name)
        add(lookup[name.lower()],name)
    for target,source in binaries.items():
        out=destination/target;out.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(source,out)
    notices=root/'share/licenses'
    if not notices.is_dir():raise RuntimeError('SDK license directory missing')
    shutil.copytree(notices,destination/'licenses/gstreamer-sdk',dirs_exist_ok=True)
    report=dict(profile='media-gstreamer-bundled',plugins=plugins,
                files=[dict(path=k,bytes=p.stat().st_size,sha256=hashlib.sha256(p.read_bytes()).hexdigest()) for k,p in sorted(binaries.items())],system_dependencies=sorted(system),
                notice_bytes=sum(p.stat().st_size for p in notices.rglob('*') if p.is_file()))
    (destination/'gstreamer-bundle.json').write_text(json.dumps(report,indent=2)+'\n')
    return report
