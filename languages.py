"""Local, user-editable language packs. English is the original interface."""
from pathlib import Path
import json
import locale
import os
import tempfile

ROOT = Path(__file__).resolve().parent
NAMES = {
    'en':'English', 'zh-CN':'简体中文', 'zh-TW':'繁體中文', 'ja':'日本語',
    'ko':'한국어', 'ru':'Русский', 'es':'Español', 'pt-BR':'Português (Brasil)',
    'de':'Deutsch', 'fr':'Français', 'vi':'Tiếng Việt', 'tr':'Türkçe',
    'id':'Bahasa Indonesia', 'it':'Italiano', 'th':'ไทย', 'pl':'Polski',
    'uk':'Українська', 'nl':'Nederlands', 'ar':'العربية', 'hi':'हिन्दी',
}

def detect(tag=None):
    if tag is None:
        import sys
        if sys.platform=='win32':
            import ctypes
            tag=locale.windows_locale.get(ctypes.windll.kernel32.GetUserDefaultUILanguage(),'')
        else:
            tag=locale.getlocale()[0] or ''
    parts=tag.split('.')[0].lower().replace('_','-').split('-')
    if parts[0]=='zh':
        return 'zh-TW' if set(parts)&{'tw','hk','mo','hant','cht'} else 'zh-CN'
    if parts[0]=='pt':
        return 'pt-BR'
    return parts[0] if parts[0] in NAMES else 'en'

def read_pack(code):
    if code not in NAMES:
        raise ValueError('Unsupported language')
    if code=='en':
        return {}
    data=json.loads((ROOT/'locales'/f'{code}.json').read_text(encoding='utf-8'))
    if not isinstance(data,dict) or not all(isinstance(v,str) for v in data.values()):
        raise ValueError('Invalid language pack: '+code)
    return {key:value for key,value in data.items() if value.strip()}


def preference_path():
    return Path(os.environ.get('LOCALAPPDATA') or Path.home())/'Antigravity Lang'/'language.txt'


def preferred(system, path=None):
    try:
        code=(path or preference_path()).read_text(encoding='utf-8').strip()
    except (OSError, UnicodeError):
        return system
    return code if code in NAMES else system


def remember(code, path=None):
    if code not in NAMES:
        raise ValueError('Unsupported language')
    path=path or preference_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=path.parent,delete=False) as tmp:
        tmp.write(code.encode('ascii'))
    try:
        os.replace(tmp.name,path)
    finally:
        Path(tmp.name).unlink(missing_ok=True)


def coverage(dictionary=None, packs=None):
    """Count the same fixed client labels in the launcher and injected menu."""
    if dictionary is None:
        dictionary=json.loads((ROOT/'dict.json').read_text(encoding='utf-8'))
    source=dictionary['exact']
    total=len(source)
    result={'en':'EN'}
    for code in list(NAMES)[1:]:
        pack=source if code=='zh-CN' else (packs[code] if packs is not None else read_pack(code))
        count=sum(bool(pack.get(key,'').strip()) for key in source)
        result[code]=f'{count}/{total} · {100*count/max(1,total):.1f}%'
    return result
