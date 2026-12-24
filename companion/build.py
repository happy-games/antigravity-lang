"""Build a self-contained offline glossary, also used by the macOS app."""
from pathlib import Path
import base64
import json
import sys
from zipfile import ZipFile, ZIP_DEFLATED

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(ROOT))
import languages

def payload():
    exact = json.loads((ROOT/'dict.json').read_text('utf8'))['exact']
    legal = json.loads((ROOT/'about.json').read_text('utf8'))
    tips = dict(line.split('|',1) for line in (HERE/'tips.txt').read_text('utf8').splitlines())
    packs = {}
    for code,name in languages.NAMES.items():
        pack = languages.read_pack(code)
        if code=='zh-CN':
            pack.update(exact)
        entries = [pack.get(key,key) for key in exact]
        count = len(exact) if code=='en' else sum(bool(pack.get(key)) for key in exact)
        labels = ['Search','No Results','Language','About','Close','Recommended','Client location',
                  'Permission Required','Refresh','Quick guide','Third-party notices','License']
        packs[code] = dict(name=name, entries=entries, count=count, tip=tips[code].split('|'),
                           labels={key:pack.get(key,key) for key in labels},
                           legal={key:legal[code][key] for key in ('terms','scope','credit','limits','support')})
    return dict(keys=list(exact), packs=packs, license=(ROOT/'LICENSE').read_text('utf8'))

def build():
    out=ROOT/'dist'
    out.mkdir(exist_ok=True)
    data=payload()
    html=(HERE/'index.html').read_text('utf8').replace('/*DATA*/',json.dumps(
        data,ensure_ascii=False,separators=(',',':')).replace('<',r'\u003c'))
    html=html.replace('QR_DATA',base64.b64encode((ROOT/'assets/kofi-qr.png').read_bytes()).decode('ascii'))
    html=html.replace('CUP_DATA',base64.b64encode((ROOT/'assets/kofi.png').read_bytes()).decode('ascii'))
    html=html.replace('LOGO_DATA',base64.b64encode((HERE/'desktop/icon.png').read_bytes()).decode('ascii'))
    (out/'Antigravity-Lang-Offline.html').write_text(html,'utf8')
    (out/'controls.json').write_text(json.dumps(data['keys']),'utf8')
    with ZipFile(out/'Antigravity-Lang-Companion-0.1.0-Source.zip','w',ZIP_DEFLATED) as z:
        z.write(ROOT/'assets/kofi-qr.png','assets/kofi-qr.png')
        z.write(ROOT/'assets/kofi.png','assets/kofi.png')
        z.write(HERE/'desktop/icon.png','companion/desktop/icon.png')
        z.write(HERE/'desktop/icon.icns','companion/desktop/icon.icns')
        for p in [ROOT/f for f in ('languages.py','LICENSE','about.json','dict.json')]+list(
                (ROOT/'locales').glob('*.json'))+list(HERE.glob('*'))+[ROOT/'.github/workflows/macos.yml']:
            if p.is_file():
                z.write(p,p.relative_to(ROOT))
    print(len(data['packs']), len(data['keys']))

if __name__=='__main__':
    build()
