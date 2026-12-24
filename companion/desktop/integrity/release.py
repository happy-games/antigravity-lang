"""Python 3.11+. Prepare from previously recorded digests, then sign separately and finish."""
import base64, hashlib, json, subprocess, sys, zipfile
from pathlib import Path
HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
OUT = ROOT/'dist/Antigravity-Lang-0.2.7'
MAN = OUT/'release.json'
PUB = (HERE/'release.spki').read_bytes()
def digest(b):
    return hashlib.sha256(b).hexdigest()

def encode(obj):
    return json.dumps(obj, ensure_ascii=False, separators=(',',':')).encode()

def b64(b):
    return base64.b64encode(b).decode()

def inventory(path):
    items = {}
    with zipfile.ZipFile(path) as z:
        for i in z.infolist():
            if i.is_dir():
                continue
            if i.filename in items:
                raise ValueError(i.filename)
            with z.open(i) as f:
                items[i.filename] = ({'link':f.read().decode()} if i.external_attr>>28==10
                    else {'sha256':hashlib.file_digest(f,'sha256').hexdigest()})
    return encode(items)

def release(prepare):
    files = {}
    assets = ['release.json','release.json.sig','Verify.cjs','Verify.html','release.spki','README-Verify.txt']
    sides = []
    for line in (HERE/'trusted.txt').read_text().splitlines():
        sha, name = line.split('  ')
        if Path(name).name != name or name in files:
            raise ValueError(name)
        p = (OUT.parent if '-2.6.6' in name else OUT)/name
        with p.open('rb') as f:
            if hashlib.file_digest(f,'sha256').hexdigest()!=sha:
                raise ValueError(name)
        rec = {'sha256':sha,'bytes':p.stat().st_size}
        files[name] = rec
        sides.append((p.with_name(name+'.sha256'),(line+'\n').encode()))
        if p.suffix=='.zip':
            data = inventory(p)
            sides.append((OUT/(name+'.files.json'),data))
            rec['inventory'] = digest(data)
    raw = encode({'version':'0.2.7 + Windows 2.6.6','files':files})
    if prepare:
        for p,data in sides:
            p.write_bytes(data)
        MAN.write_bytes(raw)
        print('Manifest SHA-256:',digest(raw))
        return
    if raw!=MAN.read_bytes() or any(p.read_bytes()!=data for p,data in sides):
        raise ValueError('release changed')
    ui = dict()
    for line in (HERE/'ui.txt').read_text(encoding='utf8').splitlines():
        code,*labels = line.split('|')
        if len(labels)!=6 or code in ui:
            raise ValueError(code)
        ui[code] = labels
    if len(ui)!=20:
        raise ValueError('locales')
    tokens = dict(PUBLIC=b64(PUB), HASH=digest(raw), INDEX=b64(raw), FINGERPRINT=digest(PUB),
                  SIG=b64((OUT/'release.json.sig').read_bytes()), UI=encode(ui).decode())
    for ext in ['cjs','html']:
        template = (HERE/('verify.'+ext)).read_text(encoding='utf8')
        for k,v in tokens.items():
            template = template.replace('@@'+k+'@@',v)
        if '@@' in template:
            raise ValueError('missing token')
        (OUT/('Verify.'+ext)).write_bytes(template.encode())
    (OUT/'release.spki').write_bytes(PUB)
    (OUT/'README-Verify.txt').write_bytes((HERE/'README-Verify.txt').read_bytes())
    for name in files:
        subprocess.run(['node',OUT/'Verify.cjs',(OUT.parent if '-2.6.6' in name else OUT)/name],check=True)
    kit = OUT.parent/'Antigravity-Lang-Verification-Kit-0.2.7.zip'
    with zipfile.ZipFile(kit,'w',zipfile.ZIP_DEFLATED) as z:
        for p in [OUT/n for n in assets]+[p for p,_ in sides]:
            z.write(p,p.name)
        for n in ['release.py','key.ps1','verify.html','verify.cjs','release.spki','trusted.txt','ui.txt',
                  'smoke.cjs','README-Verify.txt','test.py','native.py','prune.ps1']:
            z.write(HERE/n,'companion/desktop/integrity/'+n)
    with zipfile.ZipFile(kit) as z:
        if z.testzip() is not None:
            raise ValueError('verification kit damaged')
    print('Kit:',digest(kit.read_bytes()),'HTML:',digest((OUT/'Verify.html').read_bytes()))
    # Only retire older local artifacts after the signed release passes regression tests.
    subprocess.run([sys.executable,'-B','-X','utf8',HERE/'test.py'],check=True)
    subprocess.run(['pwsh','-NoProfile','-File',HERE/'prune.ps1','-Apply'],check=True)

if __name__=='__main__':
    if sys.argv[1:] not in (['prepare'],['finish']):
        sys.exit('prepare | finish')
    release(sys.argv[1]=='prepare')
