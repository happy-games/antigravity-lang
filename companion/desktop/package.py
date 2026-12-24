"""Build and inspect portable releases. No npm install or host-specific extraction."""
import argparse
import copy
import hashlib
import json
from pathlib import Path
import plistlib
import shutil
import struct
import sys
import urllib.request
from zipfile import ZipFile, ZipInfo, ZIP_DEFLATED

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
from build import ROOT, payload

VERSION='0.2.7'
ELECTRON='45.8.2'
NAME='Antigravity Lang'
BASE='Antigravity-Lang-'+VERSION
CACHE=ROOT/'build'
OUT=ROOT/'dist'/BASE
PLATFORMS={'darwin':'macOS','linux':'Linux','win32':'Windows'}
HASHES={name:digest for digest,name in (line.split(' *') for line in (HERE/'electron.sha256').read_text().splitlines())}
TARGETS=[name.split(f'v{ELECTRON}-')[1][:-4] for name in HASHES]

def digest(path):
    with path.open('rb') as file:
        return hashlib.file_digest(file,'sha256').hexdigest()

def download(target,fetch):
    name=f'electron-v{ELECTRON}-{target}.zip'
    archive=CACHE/name
    if not archive.exists() and fetch:
        CACHE.mkdir(exist_ok=True)
        part=archive.with_suffix('.part')
        urllib.request.urlretrieve(f'https://github.com/electron/electron/releases/download/v{ELECTRON}/'+name,part)
        if digest(part)!=HASHES[name]:
            raise ValueError('Unexpected runtime checksum')
        part.replace(archive)
    if digest(archive)!=HASHES[name]:
        raise ValueError(f'Check {archive} against official SHA256')
    return archive

def resources():
    data=payload()
    tips=dict(line.split('|',1) for line in (HERE/'ui.txt').read_text('utf8').splitlines())
    assert tips.keys()==data['packs'].keys()
    for code,pack in data['packs'].items():
        pack['ui']=tips[code].split('|')
        assert len(pack['ui'])==6 and all(pack['ui'])
        pack['labels']['All']=pack['entries'][data['keys'].index('All')]
        del pack['tip']
    items={k:(HERE/k).read_bytes() for k in ['index.html','dusk.png','icon.png','main.js','preload.js','client.js','view.js','style.css']}
    items['kofi-qr.png']=(ROOT/'assets/kofi-qr.png').read_bytes()
    items['kofi.png']=(ROOT/'assets/kofi.png').read_bytes()
    items['flight.png']=(ROOT/'assets/flight.png').read_bytes()
    items['dictionary.js']=('const data='+json.dumps(data,ensure_ascii=False,separators=(',',':'))+';').encode()
    items['package.json']=json.dumps(dict(name='antigravity-lang-companion',productName=NAME,
        version=VERSION,main='main.js',author='AXZEN',license='SEE LICENSE IN LICENSE')).encode()
    items['LICENSE']=(ROOT/'LICENSE').read_bytes()
    return items

def write(z,name,content):
    info=ZipInfo(name)
    info.create_system=3
    info.external_attr=0o100644 << 16
    z.writestr(info,content,compress_type=ZIP_DEFLATED)

def package(target,fetch):
    archive=download(target,fetch)
    osname,arch=target.split('-')
    mac=osname=='darwin'
    root=NAME+'.app/' if mac else NAME+'/'
    prefix=root+('Contents/Resources/' if mac else 'resources/')+'app/'
    dest=OUT/f'{BASE}-{PLATFORMS[osname]}-{arch}.zip'
    temp=dest.with_suffix('.partial')
    runner={'darwin':'Contents/MacOS/Electron','linux':'electron','win32':'electron.exe'}[osname]
    binary={'darwin':runner,'linux':'antigravity-lang','win32':NAME+'.exe'}[osname]
    files=resources()
    with ZipFile(archive) as src, ZipFile(temp,'w',ZIP_DEFLATED,compresslevel=2) as z:
        for original in src.infolist():
            entry=copy.copy(original)
            name=entry.filename
            if name.endswith('/default_app.asar') or name=='version':
                continue
            if name in ('LICENSE','LICENSES.chromium.html'):
                entry.filename=('' if mac else root)+('LICENSE.electron.txt' if name=='LICENSE' else name)
            else:
                rel=name.removeprefix('Electron.app/') if mac else name
                entry.filename=root+(binary if rel==runner else rel)
                if mac and rel=='Contents/Resources/electron.icns':
                    write(z,entry.filename,(HERE/'icon.icns').read_bytes())
                    continue
                if osname=='win32' and rel==runner:
                    from win_icon import apply_icon
                    write(z,entry.filename,apply_icon(src.read(original),HERE/'icon.ico'))
                    continue
                if mac and rel=='Contents/Info.plist':
                    plist=plistlib.loads(src.read(original))
                    for key in list(plist):
                        if key.endswith('UsageDescription') or key=='NSAppTransportSecurity':
                            del plist[key]
                    plist.update(CFBundleIdentifier='com.github.happy-games.antigravity-lang.companion',
                                 CFBundleName=NAME,CFBundleDisplayName=NAME,
                                 CFBundleVersion=VERSION,CFBundleShortVersionString=VERSION)
                    write(z,entry.filename,plistlib.dumps(plist))
                    continue
            # Keep executable bits and relative symlinks, including framework links on macOS.
            with src.open(original) as source,z.open(entry,'w') as sink:
                shutil.copyfileobj(source,sink,1024*1024)
        for file,content in files.items():
            write(z,prefix+file,content)
        for file in ['LICENSE','README.md']:
            write(z,('' if mac else root)+file,((ROOT if file=='LICENSE' else HERE)/file).read_bytes())
    with ZipFile(temp) as z:
        assert z.testzip() is None
        assert len(z.namelist())==len(set(z.namelist()))
        assert all(z.read(prefix+file)==data for file,data in files.items())
        assert not any(i.endswith(('default_app.asar','app.asar','.bak')) for i in z.namelist())
        assert z.read(('' if mac else root)+'LICENSE.electron.txt')
        assert z.getinfo(('' if mac else root)+'LICENSES.chromium.html').file_size>10000
        exe=root+binary
        head=z.open(exe).read(4096)
        if mac:
            assert head[:4]==b'\xcf\xfa\xed\xfe'
            assert struct.unpack_from('<I',head,4)[0]=={'x64':0x1000007,'arm64':0x100000c}[arch]
            assert any(i.external_attr>>28==10 for i in z.infolist())
            assert plistlib.loads(z.read(root+'Contents/Info.plist'))['CFBundleExecutable']=='Electron'
        elif osname=='linux':
            assert head.startswith(b'\x7fELF') and struct.unpack_from('<H',head,18)[0]=={'arm64':183,'x64':62}[arch]
        else:
            offset=struct.unpack_from('<I',head,60)[0]
            assert head[offset:offset+4]==b'PE\0\0'
            assert struct.unpack_from('<H',head,offset+4)[0]=={'arm64':0xaa64,'x64':0x8664}[arch]
            assert struct.unpack_from('<H',head,offset+24+68)[0]==2
        if osname!='win32':
            assert (z.getinfo(exe).external_attr>>16)&0o111
    temp.replace(dest)
    print(dest.name,digest(dest),flush=True)

def source():
    with ZipFile(OUT/(BASE+'-Source.zip'),'w',ZIP_DEFLATED) as z:
        for name in ['assets/kofi-qr.png','assets/kofi.png','assets/flight.png','languages.py','LICENSE','about.json','dict.json','companion/build.py','companion/tips.txt']:
            z.write(ROOT/name,name)
        for p in sorted(list((ROOT/'locales').glob('*.json'))+list(HERE.glob('*'))):
            if p.is_file() and p.suffix in {'.ico','.icns','.json','.py','.js','.png','.html','.txt','.md','.sha256','.css'}:
                z.write(p,p.relative_to(ROOT))
        z.write(HERE/'README.md','README.md')

if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--target',choices=TARGETS+['all','source'],default='all')
    parser.add_argument('--download',action='store_true')
    args=parser.parse_args()
    OUT.mkdir(parents=True,exist_ok=True)
    for target in TARGETS:
        if args.target in (target,'all'):
            package(target,args.download)
    if args.target in ('source','all'):
        source()
        (OUT/'SHA256SUMS.txt').write_text(''.join(digest(p)+'  '+p.name+'\n' for p in sorted(OUT.glob(BASE+'-*.zip'))),'ascii')
