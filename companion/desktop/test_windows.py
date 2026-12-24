"""Run a Windows x64 integration test on a fresh, instrumented copy of the ZIP."""
import json
import os
from pathlib import Path
import subprocess
import tempfile
from zipfile import ZipFile
from package import OUT, BASE, ROOT

if os.name!='nt':
    raise SystemExit('Windows required')
with tempfile.TemporaryDirectory(dir=ROOT/'build',ignore_cleanup_errors=True) as folder:
    base=Path(folder)
    with ZipFile(OUT/(BASE+'-Windows-x64.zip')) as z:
        z.extractall(base)
    extracted=base/'Antigravity Lang'
    main=extracted/'resources/app/main.js'
    result=base/'test.json'
    main.write_text(main.read_text('utf8').replace("window?.show()","void 0")+r"""
const fs=require('node:fs');
function finish(value) {
  fs.writeFileSync(process.env.AGL_TEST_REPORT,JSON.stringify(value));
  app.quit();
}
setTimeout(()=>finish({error:'timeout'}),15000);
app.once('browser-window-created',(_e,w)=>{
  w.webContents.once('did-finish-load',async()=>{
    try {
      const report=await w.webContents.executeJavaScript('('+probe.toString()+')()');
      finish(report);
    } catch(error){finish({error:String(error)})}
  });
});
async function probe(){
  for(let i=0;i<50 && !document.querySelector('article');i++)await new Promise(r=>setTimeout(r,100));
  const info=await window.companion.startup();
  const detected=await window.companion.detect();
  const pin=await window.companion.pin(true);
  await window.companion.pin(false);
  const choices=document.querySelectorAll('#choices button');
  function choose(code){
    document.getElementById('lang').click();
    document.querySelector('[data-code="'+code+'"]').click();
  }
  for(const b of choices){
    choose(b.dataset.code);
    if(document.querySelectorAll('#list article').length!==927)throw Error('incomplete list');
  }
  choose('ar');
  const rtl=document.documentElement.dir==='rtl';
  choose('zh-CN');
  const q=document.getElementById('q');
  q.value='Settings';q.dispatchEvent(new Event('input'));
  return {info,pin,rtl,count:choices.length,detected:detected.map(i=>i.version),
    match:document.querySelector('article b')?.textContent};
}
""",'utf8')
    env=dict(os.environ,AGL_TEST_REPORT=str(result),APPDATA=str(base/'settings'))
    subprocess.run([str(extracted/'Antigravity Lang.exe'),'--user-data-dir='+str(base/'profile')],
        cwd=extracted,env=env,timeout=35,check=True)
    data=json.loads(result.read_text('utf8'))
    print(data)
    assert data['count']==20 and data['rtl'] and data['match']=='设置' and data['pin']
    assert data['info']['arch']=='x64' and data['info']['platform']=='win32'
