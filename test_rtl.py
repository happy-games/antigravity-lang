"""Run local bidi layout checks with ANTIGRAVITY_TEST_BROWSER pointing to Chrome/Edge."""
import os
import runpy
import subprocess
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace

from patcher import build_runtime_js

class DirectionTests(unittest.TestCase):
    def test_hit_rectangles(self):
        cls=runpy.run_path(str(Path(__file__).with_name("desktop.pyw")))["Window"]
        app=cls.__new__(cls)
        app.s=1.5
        for code in ("en","ar","ja","ar","zh-CN"):
            app.language=code
            x=app.logical_x(30,375)
            self.assertEqual(x,295 if code=="ar" else 30)
            app.controls={"patch":(x,393,375,50,None)}
            self.assertEqual(app.hit(SimpleNamespace(x=app.px(x+40),y=app.px(410))),"patch")
            self.assertIsNone(app.hit(SimpleNamespace(x=app.px(65 if code=="ar" else 630),y=app.px(410))))

    @unittest.skipUnless(os.getenv("ANTIGRAVITY_TEST_BROWSER"),"optional Chromium layout test")
    def test_browser_layout(self):
        with tempfile.TemporaryDirectory() as folder:
            base=Path(folder)
            (base/"runtime.js").write_bytes(build_runtime_js(language="ar"))
            page=base/"test.html"
            page.write_text(FIXTURE,encoding="utf-8")
            result=subprocess.run([os.environ["ANTIGRAVITY_TEST_BROWSER"],"--headless",
                "--user-data-dir="+str(base/"profile"),"--no-first-run","--disable-background-networking",
                "--disable-extensions","--no-default-browser-check","--dump-dom",page.as_uri()],
                capture_output=True,timeout=45)
            self.assertIn(b'data-result="passed"',result.stdout,
                          result.stdout[:240]+result.stderr[-300:])

FIXTURE=r"""
<!DOCTYPE html><html lang="en-US" dir="ltr"><meta charset="utf-8">
<style>body{direction:ltr}#root{display:flex;width:650px}aside{width:140px}main{flex:1}</style>
<body><div id="root"><aside>Projects</aside><main><button>Settings</button>
<pre><code>Settings</code></pre><kbd>Ctrl + Alt + L</kbd>
<span data-file-path>C:\test\test.js</span><span data-command-id>/gdrive</span>
<div class="monaco-editor"><span>Settings</span></div><div class="xterm">Settings</div>
<div data-message-body>Settings</div><input type="url" value="https://example.org">
<span id="slash">/gdrive</span>
<button role="switch" aria-checked="true" style="display:flex;width:44px;padding:4px;border:0">
<span style="width:16px;height:16px;transform:translateX(20px)"></span></button>
<button class="agy-button"><span class="text-sm">Ctrl<span class="mx-0.5">+</span>K</span></button>
<div class="fixed top-0 right-0 flex items-center justify-end"></div>
<div class="absolute left-0 top-0 flex items-center shrink-0 z-50"></div>
</main></div><script src="runtime.js"></script><script>
const q=s=>document.querySelector(s);
function check(ok,id){
 if (!ok) {document.body.dataset.result=id;throw Error(id);}
}
function press(code){
 window.dispatchEvent(new KeyboardEvent('keydown',{ctrlKey:true,altKey:true,code}));
}
function verify(ar){
 const html=document.documentElement;
 check(html.dir===(ar?'rtl':'ltr') && html.lang===(ar?'ar':'en-US'),'attributes');
 check((q('aside').getBoundingClientRect().left>q('main').getBoundingClientRect().left)===ar,'sidebar');
 check(getComputedStyle(q('main')).direction===(ar?'rtl':'ltr'),'main');
 check(getComputedStyle(q('.agy-button')).direction==='ltr','shortcut order');
 check(getComputedStyle(q('#slash')).direction==='ltr' && q('#slash').textContent==='/gdrive','slash');
 check(ar || !q('[data-ag-latin]'),'direction marker leak');
 const track=q('[role=switch]').getBoundingClientRect(), knob=q('[role=switch] span').getBoundingClientRect();
 check(knob.left>=track.left && knob.right<=track.right && (knob.left-track.left<10)===ar,'toggle');
 check(getComputedStyle(q('.fixed')).direction==='ltr','caption');
 for(const el of document.querySelectorAll('pre,code,kbd,[data-file-path],[data-command-id],.monaco-editor span,.xterm,input'))
   check(getComputedStyle(el).direction==='ltr','code');
 for(const el of document.querySelectorAll('code,.monaco-editor span,.xterm,[data-message-body]'))
   check(el.textContent==='Settings','protected');
 check(document.querySelectorAll('style').length===(ar?2:1),'style leak');
}
verify(true);
const late=document.createElement('div');late.setAttribute('role','menu');late.dir='ltr';
document.body.append(late);check(getComputedStyle(late).direction==='rtl','late menu');
press('KeyK');
const options=q('dialog').querySelectorAll('button[lang]');
check(options.length===20 && options[0].getBoundingClientRect().left>options[1].getBoundingClientRect().left,'menu');
q('dialog button[lang="ja"]').click();
verify(false);
press('KeyK');q('dialog[open] button[lang="ar"]').click();
verify(true);
press('KeyL');verify(false);
press('KeyL');verify(true);
press('KeyL');verify(false);
document.body.dataset.result='passed';
</script></body></html>
"""
