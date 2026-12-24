import json
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import languages
import patcher
from asar_util import build_asar_from_dict, read_file_from_asar


class LanguageTests(unittest.TestCase):
    def test_release_fixed_labels(self):
        source = json.loads(languages.ROOT.joinpath("dict.json").read_bytes())["exact"]
        self.assertGreaterEqual(len(source), 927)
        for code, label in languages.coverage().items():
            if code == "en":
                continue
            with self.subTest(language=code):
                pack = source if code == "zh-CN" else languages.read_pack(code)
                missing = [k for k in source if pack.get(k, "").strip() in
                           ("", "-", "...", "…", "TODO", "TBD")]
                self.assertEqual(missing, [])
                self.assertEqual(label, f"{len(source)}/{len(source)} · 100.0%")

    def test_preference_and_fallback(self):
        with tempfile.TemporaryDirectory() as folder:
            path=Path(folder)/'language.txt'
            self.assertEqual(languages.preferred('fr',path),'fr')
            languages.remember('ja',path)
            self.assertEqual(languages.preferred('fr',path),'ja')
            path.write_text('invalid',encoding='utf8')
            self.assertEqual(languages.preferred('fr',path),'fr')
            with patch.object(languages,'ROOT',Path(folder)):
                (path.parent/'locales').mkdir()
                (path.parent/'locales/ja.json').write_text('{"Open":"  "}',encoding='utf8')
                self.assertEqual(languages.read_pack('ja'),{})

    def test_fixed_coverage(self):
        packs={code:{'one':'1','extra':'2','two':' '} for code in languages.NAMES}
        labels=languages.coverage({'exact':{'one':'一','two':'二'}},packs)
        self.assertEqual(labels['zh-CN'],'2/2 · 100.0%')
        self.assertEqual(labels['ja'],'1/2 · 50.0%')
        self.assertEqual(labels['en'],'EN')

    def test_launcher_translations(self):
        import ast
        import runpy
        source=languages.ROOT/'desktop.pyw'
        gui=runpy.run_path(str(source))
        app=gui['Window'].__new__(gui['Window'])
        keys={n.args[0].value for n in ast.walk(ast.parse(source.read_text(encoding='utf8')))
              if isinstance(n,ast.Call) and isinstance(n.func,ast.Attribute) and n.func.attr=='t'}
        for code in languages.NAMES:
            app.language=code
            app.pack=languages.read_pack(code)
            if code!='en':
                self.assertFalse(keys-set(app.pack),code)
            if not code.startswith('zh'):
                for issue in ['未找到客户端','请先打开 Antigravity 主窗口。','缺少备份','未知异常']:
                    self.assertNotIn(issue,app.explain(issue))

    def test_language_resolution(self):
        self.assertEqual(len(languages.NAMES),20)
        for tag, code in [('zh-Hant-HK','zh-TW'), ('zh_CN','zh-CN'), ('pt_PT','pt-BR'),
                          ('ja_JP','ja'),('xx','en'),('ar-SA','ar')]:
            self.assertEqual(languages.detect(tag),code)
        with self.assertRaises(ValueError):
            languages.read_pack('../dict')

    def test_buttons(self):
        for code in languages.NAMES:
            if code=='en':
                continue
            data=languages.read_pack(code)
            self.assertNotEqual(data['Restore English'], data['Apply patch'])
            if code!='zh-CN':
                self.assertNotEqual(data['Allow'],data['Deny'])
                self.assertNotEqual(data['Allow Once'],data['Always Allow'])
                self.assertTrue(data['Settings'])

    @patch('patcher.is_antigravity_running',return_value=False)
    def test_reinstall_restore(self,_):
        with tempfile.TemporaryDirectory() as folder:
            path=Path(folder)/'app.asar'
            build_asar_from_dict(path,{'index.html':b'<head></head>'})
            original=path.read_bytes()
            with self.assertRaises(ValueError):
                patcher.patch_asar(path,language='xx')
            self.assertFalse(path.with_suffix('.asar.bak').exists())
            for code in ['ja','ar','en','zh-CN']:
                patcher.patch_asar(path,language=code)
                self.assertEqual(path.with_suffix('.asar.bak').read_bytes(),original)
                js=read_file_from_asar(path,patcher.INJECT_FILENAME)
                self.assertIn(('"defaultLanguage":"'+code+'"').encode(),js)
            patcher.restore_asar(path)
            self.assertEqual(path.read_bytes(),original)

    @unittest.skipUnless(shutil.which('node'),'requires Node.js')
    def test_keyboard_and_saved_language(self):
        runtime=patcher.build_runtime_js(language='fr').decode()
        script=r"""
const assert=require('node:assert/strict');
const storage=new Map();
let handler,dialog;
const el=()=>({style:{},children:[],append(...nodes){this.children.push(...nodes)},
  setAttribute(){},showModal(){dialog=this},close(){this.onclose()},remove(){dialog=null}});
global.Node={ELEMENT_NODE:1,TEXT_NODE:3,DOCUMENT_NODE:9};
global.NodeFilter={SHOW_ELEMENT:1,SHOW_TEXT:4};
global.MutationObserver=class{observe(){}};
const parent={nodeType:1,tagName:'BUTTON',getAttribute(){return null}};
const text={nodeType:3,nodeValue:'Settings',parentElement:parent};
global.document={body:{...parent,append(){}},getElementById(){return null},
  createElement:el,createTreeWalker(){let first=true;return {nextNode(){if(first){first=false;return text;}}}}};
global.setTimeout=()=>0;
function reload(){
 text.nodeValue='Settings';
 global.window={localStorage:{getItem:k=>storage.get(k),setItem:(k,v)=>storage.set(k,v)},
 addEventListener(type,fn){if(type==='keydown')handler=fn}};
""" +runtime+r"""
}
function press(code){handler({code,ctrlKey:true,altKey:true,preventDefault(){}})}
reload();
assert.equal(text.nodeValue,'Paramètres');
press('KeyK');
const buttons=dialog.children[2].children;
assert.equal(buttons.length,20);
assert.match(buttons.find(b=>b.lang==='ja').children[0].textContent,/^\d+\/\d+ · \d+\.\d%$/);
buttons.find(b=>b.lang==='ja').onclick();
assert.equal(text.nodeValue,'設定');
press('KeyL');
assert.equal(text.nodeValue,'Settings');
reload();
assert.equal(text.nodeValue,'Settings');
press('KeyL');
assert.equal(text.nodeValue,'設定');
reload();
assert.equal(text.nodeValue,'設定');
"""
        run=subprocess.run(['node'],input=script.encode(),capture_output=True)
        self.assertEqual(run.returncode,0,run.stderr.decode(errors='replace')[-1200:])

    @unittest.skipUnless(shutil.which('node'),'requires Node.js')
    def test_live_languages(self):
        runtime=patcher.build_runtime_js().decode().replace('  start();\n})();',
            '  globalThis.api={selectLanguage,processTextNode,processElementAttrs,translateString};\n})();')
        script=r"""
const assert=require("node:assert/strict");
const store=new Map();
global.window={localStorage:{getItem:k=>store.get(k),setItem:(k,v)=>store.set(k,v)}};
global.Node={ELEMENT_NODE:1,TEXT_NODE:3,DOCUMENT_NODE:9};
global.NodeFilter={SHOW_ELEMENT:1,SHOW_TEXT:4};
const parent={nodeType:1,tagName:"BUTTON",getAttribute:k=>k==="title"?parent.title:null,
  title:"Settings",setAttribute:(k,v)=>parent[k]=v};
const label={nodeType:3,parentElement:parent,nodeValue:"Settings"};
const code={nodeType:3,parentElement:{nodeType:1,tagName:"CODE"},nodeValue:"Settings"};
const msg={nodeType:3,parentElement:{nodeType:1,tagName:"DIV",closest:s=>s.includes("data-message-body")},nodeValue:"Settings"};
const file={nodeType:3,parentElement:parent,nodeValue:"C:\\dir\\Settings"};
global.document={body:parent,createTreeWalker(){
 const nodes=[label,code,msg,file];
 return {nextNode(){return nodes.shift()}};
}};
""" +runtime+ "\nconst expected="+json.dumps({code:
            ('Settings' if code=='en' else '设置' if code=='zh-CN' else languages.read_pack(code)['Settings'])
            for code in languages.NAMES})+r""";
for (const [lang,value] of Object.entries(expected)){
  api.selectLanguage(lang);
  assert.equal(label.nodeValue.replace(/[\u2067\u2069]/g,''),value,lang);
  assert.equal(parent.title,value,lang);
  assert.equal(code.nodeValue,'Settings');
  assert.equal(msg.nodeValue,'Settings');
  assert.equal(file.nodeValue,'C:\\dir\\Settings');
  assert.equal(api.translateString('/gdrive'),'/gdrive');
  assert.equal(api.translateString('Unlisted sample string'),'Unlisted sample string');
  for(const selector of ['data-file-name','data-command-id','data-user-content','data-project-name','data-skill-name','data-conversation-title','data-plugin-name','contenteditable']){
    const protectedEl={...parent,title:'Settings',closest:s=>s.includes(selector)};
    const protectedText={nodeType:3,parentElement:protectedEl,nodeValue:'Settings'};
    api.processTextNode(protectedText);
    api.processElementAttrs(protectedEl);
    assert.equal(protectedText.nodeValue,'Settings');
    assert.equal(protectedEl.title,'Settings');
  }
}
api.selectLanguage('en');
assert.equal(label.nodeValue,'Settings');
assert.equal(parent.title,'Settings');
api.selectLanguage('ja');
label.nodeValue='User text';
api.selectLanguage('de');
assert.equal(label.nodeValue,'User text');
"""
        run=subprocess.run(['node'],input=script.encode(),capture_output=True)
        self.assertEqual(run.returncode,0,run.stderr.decode(errors='replace')[-1200:])
