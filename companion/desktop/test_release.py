"""Run from the project root. Use a temporary profile, no real client calls."""
import os
import tempfile
import subprocess
from pathlib import Path
from package import resources

CHECK="""
(async()=>{
function check(c){if(!c)throw new Error('check failed')}
check(selected==='zh-CN' && codes.length===20 && data.keys.length===927);
for(const code of codes){
  el('lang').click();check(el('picker').open);
  el('choices').children[codes.indexOf(code)].click();check(!el('picker').open);
  check(selected===code && el('list').children.length===927);
  check((document.documentElement.dir==='rtl')===(code==='ar'));
  check(document.body.scrollWidth<=innerWidth);
  check(el('coverage').textContent.includes('100.0%'));
  el('about').click();check(el('info').open);
  for(const tab of tabs){
    tab.click();check(!el(tab.getAttribute('aria-controls')).hidden);
    check(el('info').scrollWidth<=el('info').clientWidth);
  }
  el('close').click();
}
selected='zh-CN';render();
el('q').value='设置';search();check(el('list').firstChild.firstChild.textContent==='Settings');
el('q').value='Settings';search();check(el('list').firstChild.children[1].textContent==='设置');
el('list').firstChild.lastChild.click();el('stars').click();
check(el('list').children.length===1 && read('favorites',[])[0]==='Settings');
el('list').firstChild.lastChild.click();check(el('list').children.length===0);
el('all').click();el('q').value='<img src=x>';search();check(!el('list').children.length);
await el('pin').onclick();check(el('pin').getAttribute('aria-pressed')==='true');
await scan('pick');check(el('status').textContent.includes('2.42.0'));
document.dispatchEvent(new KeyboardEvent('keydown',{ctrlKey:true,code:'KeyK'}));
check(document.activeElement===el('q'));
document.body.dataset.result='passed';
})().catch(e=>document.body.dataset.result=e.stack);
"""
MOCK="""window.companion={startup:async()=>({locale:'zh-Hans',platform:'win32',arch:'x64'}),
detect:async()=>[],pick:async()=>[{version:'2.42.0',root:'fixture'}],pin:async x=>x};"""
with tempfile.TemporaryDirectory() as folder:
    root=Path(folder)
    for name,content in resources().items():
        (root/name).write_bytes(content)
    subprocess.run(['node',str(Path(__file__).with_name('test.js')),folder],check=True)
    script=root/'view.js'
    script.write_text(MOCK+script.read_text('utf8').replace('start();','start().then(()=>{'+CHECK+'});'),'utf8')
    for width in (388,950):
        res=subprocess.run([os.environ['ANTIGRAVITY_TEST_BROWSER'],'--headless','--no-first-run',
            '--disable-background-networking','--disable-extensions','--window-size='+str(width)+',760',
            '--user-data-dir='+str(root/str(width)),'--dump-dom',(root/'index.html').as_uri()],
            capture_output=True,timeout=60,check=True)
        assert b'data-result="passed"' in res.stdout[:4000],res.stdout[:1200]
        print('passed',width)
