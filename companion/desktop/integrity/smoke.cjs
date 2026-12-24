// Add only to a temporary test copy after checking the release signature.
const finish=(ok,info)=>{
  if(process.env.AGL_RESULT_PATH)require('node:fs').writeFileSync(process.env.AGL_RESULT_PATH,JSON.stringify(info));
  console.log('AGL_RESULT', JSON.stringify(info));
  app.exit(ok?0:1);
};
app.once('browser-window-created',(_event,w)=>{
  w.webContents.once('did-finish-load',async()=>{
    try {
      const result=await w.webContents.executeJavaScript('('+probe.toString()+')()');
      finish(result.count===20 && result.rtl && result.match==='设置' && result.favorite && result.about,result);
    } catch(error){finish(false,String(error))}
  });
});
setTimeout(()=>finish(false,'timeout'),20000);
async function probe(){
  for(let i=0;i<80&&!document.querySelector('article');i++)await new Promise(r=>setTimeout(r,100));
  const info=await window.companion.startup();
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
  const match=document.querySelector('article b').textContent;
  document.querySelector('article button').click();
  document.querySelector('#stars').click();
  const favorite=document.querySelectorAll('article').length===1;
  document.querySelector('#about').click();
  return {info,count:choices.length,rtl,match,favorite,about:document.getElementById('info').open};
}
