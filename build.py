"""Build the Windows GUI and distribute only explicitly selected files."""
from pathlib import Path
from zipfile import ZipFile, ZIP_DEFLATED
import hashlib
import json
import os
import struct
import subprocess
import sys
import PyInstaller

HERE = Path(__file__).resolve().parent
VERSION = json.loads((HERE/'dict.json').read_text(encoding='utf-8'))['meta']['version']
NAME = f'Antigravity-Lang-{VERSION}'
DATA = ['about.json','dict.json','marketplace.json','i18n_inject.js','LICENSE','THIRD_PARTY_NOTICES.txt']
from languages import NAMES
PACKS = [f'locales/{code}.json' for code in NAMES if code != 'en']


def notices():
    python = Path(sys.base_prefix)
    pyinstaller = Path(PyInstaller.__file__).parent.parent
    paths = [('Python',python/'LICENSE.txt'), ('Tcl/Tk',python/'tcl/tk8.6/license.terms'),
             ('PyInstaller bootloader',pyinstaller/f'pyinstaller-{PyInstaller.__version__}.dist-info/licenses/COPYING.txt')]
    text = '\n\n'.join(title+'\n'+path.read_text(encoding='utf-8') for title,path in paths)
    import ssl
    text += ('\n\n'+ssl.OPENSSL_VERSION+' (libcrypto and libssl)\n'
             'OpenSSL Project — Apache License 2.0 (full text above)\n'
             'https://openssl-library.org/source/\n')
    (HERE/'THIRD_PARTY_NOTICES.txt').write_text(text,encoding='utf-8')


def build():
    os.chdir(HERE)
    if sys.platform != 'win32' or struct.calcsize('P') != 8:
        raise SystemExit('请使用 64 位 Windows Python。')
    subprocess.run([sys.executable,'artwork.py'],check=True)
    subprocess.run([sys.executable,'-m','unittest'],check=True)
    notices()
    work = HERE/'build'
    work.mkdir(exist_ok=True)
    version = tuple(map(int,VERSION.split('.')))+(0,)
    metadata = work/'version.txt'
    metadata.write_text(f"""VSVersionInfo(
      ffi=FixedFileInfo(filevers={version}, prodvers={version}, mask=63, flags=0, OS=262148, fileType=1, subtype=0, date=(0,0)),
      kids=[StringFileInfo([StringTable('080404B0',[
        StringStruct('FileDescription','Antigravity Lang'),
        StringStruct('ProductName','Antigravity Lang'),
        StringStruct('LegalCopyright','© 2026 AXZEN (@happy-games)'),
        StringStruct('OriginalFilename','{NAME}.exe'),
        StringStruct('FileVersion','{VERSION}'),
        StringStruct('ProductVersion','{VERSION}')])]),
        VarFileInfo([VarStruct('Translation',[2052,1200])])])""",encoding='utf-8')
    args = [sys.executable,'-m','PyInstaller','--onefile','--windowed','--noupx',
            '--noconfirm','--name',NAME,'--icon',str(HERE/'assets/app.ico'),'--log-level','WARN',
            '--version-file',str(metadata),'--specpath',str(work),'--distpath',str(HERE/'dist')]
    for src in DATA+['assets']+PACKS:
        args.extend(['--add-data',str(HERE/src)+os.pathsep+('assets' if src=='assets' else str(Path(src).parent))])
    subprocess.run(args+[str(HERE/'desktop.pyw')],check=True)
    exe = HERE/'dist'/f'{NAME}.exe'
    data=exe.read_bytes()
    pe=struct.unpack_from('<I',data,60)[0]
    assert struct.unpack_from('<H',data,pe+24+68)[0]==2, 'Expected Windows GUI subsystem'
    archive=exe.parent/f'{NAME}-Source.zip'
    with ZipFile(archive,'w',ZIP_DEFLATED) as z:
        for f in DATA+PACKS+['languages.py','locale_report.py','test_languages.py','test_rtl.py','README.md','desktop.pyw','asar_util.py','patcher.py','test_patcher.py',
                      'artwork.py','build.py','requirements-build.txt','.gitignore','test_desktop.py']:
            z.write(f)
        for f in sorted(Path('assets').glob('*')):
            if f.name in ('app.ico','logo.png','flight.png','kofi.png','kofi-qr.png') or (f.name.startswith(('panel','badge','cup')) and f.suffix=='.png' and f.stem.removeprefix('panel').removeprefix('badge').removeprefix('cup').isdigit()):
                z.write(f)
    with ZipFile(archive) as z:
        assert z.testzip() is None
    (exe.parent/f'{NAME}-SHA256SUMS.txt').write_text(''.join(
        hashlib.sha256(p.read_bytes()).hexdigest()+'  '+p.name+'\n' for p in (exe,archive)),encoding='ascii')


if __name__=='__main__':
    build()
