"""Compare desktop packages and validate relative framework links even on Windows."""
import hashlib
import subprocess, sys, tempfile
import posixpath
from pathlib import Path
from zipfile import ZipFile
from package import BASE, OUT, PLATFORMS, TARGETS, digest, resources

def verify_links(z):
    links={i.filename: z.read(i).decode() for i in z.infolist() if i.external_attr>>28==10}
    paths={i.rstrip('/') for i in z.namelist()}
    for link in links:
        path=link
        for _ in range(24):
            prefix=next((k for k in links if k==path or path.startswith(k+'/')),None)
            if not prefix:
                break
            path=posixpath.normpath(posixpath.join(posixpath.dirname(prefix),links[prefix])+path[len(prefix):])
            assert path.startswith('Antigravity Lang.app/'),(link,path)
        assert path not in links and path in paths,(link,path)
    return len(links)

def verify():
    expected=resources()
    manifest={name:h for h,name in (line.split('  ') for line in (OUT/'SHA256SUMS.txt').read_text().splitlines())}
    assert len(manifest)==7
    for filename,sha in manifest.items():
        assert Path(filename).name==filename and digest(OUT/filename)==sha
    for target in TARGETS:
        osname,arch=target.split('-')
        file=OUT/f'{BASE}-{PLATFORMS[osname]}-{arch}.zip'
        with ZipFile(file) as z:
            prefix=next(name[:-len('index.html')] for name in z.namelist() if name.endswith('/app/index.html'))
            for k,v in expected.items():
                assert z.read(prefix+k)==v,(target,k)
            links=verify_links(z)
            assert links>0 if osname=='darwin' else links==0
            print(file.name, 'identical resources;',links,'links OK')
    with ZipFile(OUT/(BASE+'-Source.zip')) as z:
        assert z.testzip() is None
        assert 'companion/desktop/package.py' in z.namelist()
        assert not any(n.endswith(('.exe','.asar','.bak')) for n in z.namelist())
        with tempfile.TemporaryDirectory() as folder:
            z.extractall(folder)
            cmd="import sys,hashlib;sys.path.insert(0,'companion/desktop');import package;print(hashlib.sha256(package.resources()['dictionary.js']).hexdigest())"
            actual=subprocess.check_output([sys.executable,'-X','utf8','-c',cmd],cwd=folder)
            assert actual.decode().strip()==hashlib.sha256(expected['dictionary.js']).hexdigest()
    print('PASS' ,hashlib.sha256(expected['dictionary.js']).hexdigest())

if __name__=='__main__':
    verify()
