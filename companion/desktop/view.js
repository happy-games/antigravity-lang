'use strict';
const el=id=>document.getElementById(id);
const native=window.companion;
const codes=Object.keys(data.packs);
const set=(id,value)=>{el(id).textContent=value};
function detect(tag){
  const code=tag.toLowerCase().split('-')[0];
  if(code==='zh')return /hant|tw|hk|mo/i.test(tag)?'zh-TW':'zh-CN';
  if(code==='pt')return 'pt-BR';
  return codes.includes(code)?code:'en';
}
function read(key,fallback){
  try{return JSON.parse(localStorage.getItem('agl-'+key))??fallback}catch{return fallback}
}
function save(key,value){
  try{localStorage.setItem('agl-'+key,JSON.stringify(value))}catch{}
}
const saved=read('favorites',[]);
const favorites=new Set(Array.isArray(saved)?saved.filter(k=>data.keys.includes(k)):[]);
const priority=['New Conversation','Settings','Projects','Models & Usage','Permissions','Plugins','Keyboard Shortcuts'];
const rank=i=>priority.indexOf(data.keys[i])+1||99;
const order=[...data.keys.keys()].sort((a,b)=>rank(a)-rank(b));
let selected,system,starred=false,client=null,platform='',version='0.2.7',arch='';
const current=()=>data.packs[selected];
function starButton(button,i){
  const on=favorites.has(data.keys[i]);
  button.textContent=on?'★':'☆';
  button.setAttribute('aria-pressed',String(on));
  button.setAttribute('aria-label',current().ui[0]+' · '+data.keys[i]);
}
function row(i){
  const a=document.createElement('article'),s=document.createElement('span'),b=document.createElement('b');
  s.lang='en';s.dir='ltr';s.textContent=data.keys[i];
  b.dir='auto';b.textContent=current().entries[i]||data.keys[i];
  const button=document.createElement('button');
  starButton(button,i);
  button.onclick=()=>{
    const key=data.keys[i];
    if(favorites.has(key))favorites.delete(key);else favorites.add(key);
    save('favorites',[...favorites]);
    if(starred)search();else starButton(button,i);
  };
  a.append(s,b,button);
  return a;
}
function search(){
  const q=el('q').value.trim().toLowerCase(),p=current();
  const groups=[[],[],[]];
  for(const i of order){
    if(starred&&!favorites.has(data.keys[i]))continue;
    const values=[data.keys[i].toLowerCase(),p.entries[i].toLowerCase()];
    if(!q||values.includes(q))groups[0].push(i);
    else if(values.some(v=>v.startsWith(q)))groups[1].push(i);
    else if(values.some(v=>v.includes(q)))groups[2].push(i);
  }
  const results=groups.flat();
  el('list').replaceChildren(...results.map(row));
  set('count',results.length?results.length+' / '+data.keys.length:p.labels['No Results']);
  el('all').setAttribute('aria-pressed',String(!starred));
  el('stars').setAttribute('aria-pressed',String(starred));
}
function showClient(){
  if(!client)return;
  set('status',client.length?client.map(c=>'Antigravity '+c.version+'\n'+c.root).join('\n'):current().ui[3]);
}
function render(){
  const p=current(),l=p.labels,mod=platform==='darwin'?'⌘':'Ctrl';
  document.documentElement.lang=selected;
  document.documentElement.dir=selected==='ar'?'rtl':'ltr';

  el('q').placeholder=l.Search+'…';el('q').setAttribute('aria-label',l.Search);
  set('supportLabel',p.legal.support);
  el('support').title=p.legal.support+' · https://ko-fi.com/I4B52D1290';
  el('support').setAttribute('aria-label',el('support').title);
  set('language',l.Language);set('about',l.About);
  set('pin',p.ui[1]);set('all',l.All);set('stars','★ '+p.ui[0]);set('tip',p.ui[2]);
  set('coverage',p.count+' / '+data.keys.length+' · '+(100*p.count/data.keys.length).toFixed(1)+'%');
  set('help',l['Quick guide']);set('instructions',p.ui[2]);
  set('hotkey',mod+' K');set('keySearch',mod+' K');set('keyLang',mod+' L');
  set('searchLabel',l.Search);set('langLabel',l.Language);
  set('heading','Antigravity Lang');set('build',['v'+version,({darwin:'macOS',win32:'Windows',linux:'Linux'})[platform]||platform,arch].join(' · '));
  set('location',l['Client location']);set('pick',p.ui[4]);set('detect',l.Refresh);
  set('notices',l['Third-party notices']+' · Electron / Chromium · LICENSE.electron.txt · LICENSES.chromium.html');
  set('risk',p.ui[5]);
  for(const k of ['terms','scope','credit','limits'])set(k,p.legal[k]);
  set('license',l.License+' · 中文');set('original',data.license);
  dialogs(p,l);showClient();search();
}
async function scan(method){
  el('detect').disabled=el('pick').disabled=true;
  try{client=(await native[method]())??client}catch{client=[]}
  el('detect').disabled=el('pick').disabled=false;
  showClient();
}
const tabs=[...document.querySelectorAll('.tabs button')];
function activate(tab){
  for(const item of tabs){
    const active=item===tab;
    item.setAttribute('aria-selected',String(active));
    item.tabIndex=active?0:-1;
    el(item.getAttribute('aria-controls')).hidden=!active;
  }
  document.querySelector('.sheet').scrollTop=0;
}
function setupDialogs(){
  for(const button of document.querySelectorAll('.exit'))button.onclick=()=>button.closest('dialog').close();
  for(const tab of tabs){
    tab.setAttribute('role','tab');
    const pane=el(tab.getAttribute('aria-controls'));
    pane.setAttribute('role','tabpanel');
    pane.setAttribute('aria-labelledby',tab.id);
    pane.tabIndex=0;
    tab.onclick=()=>activate(tab);
  }
  el('choices').replaceChildren(...codes.map(code=>{
    const b=document.createElement('button'),name=document.createElement('strong'),detail=document.createElement('small');
    b.dataset.code=code;b.toggleAttribute('data-recommended',code===system);
    name.lang=code;name.dir='auto';name.textContent=data.packs[code].name;
    detail.dir='ltr';
    b.append(name,detail);
    b.onclick=()=>{
      selected=code;save('locale',code);el('picker').close();render();
    };
    return b;
  }));
  for(const group of [el('choices'),tabs[0].parentElement]){
    group.onkeydown=e=>{
      const items=[...group.children],i=items.indexOf(e.target);
      if(i<0)return;
      const sign=selected==='ar'?-1:1;
      const n=getComputedStyle(group).gridTemplateColumns.split(' ').length;
      const step={ArrowLeft:-sign,ArrowRight:sign,ArrowDown:n,ArrowUp:-n,Home:-i,End:items.length-1-i}[e.key];
      if(step===undefined)return;
      e.preventDefault();
      const next=items[(i+step+items.length)%items.length];
      if(group!==el('choices'))activate(next);
      next.focus();
    };
  }
  el('lang').onclick=()=>{
    el('picker').showModal();
    el('choices').querySelector('[aria-pressed=true]').focus();
  };
}
function dialogs(p,l){
  set('lang',p.name);set('pickerTitle',l.Language);
  set('recommend','★  '+l.Recommended+'  ·  '+data.packs[system].name);
  set('overview',l.About);set('third',l['Third-party notices']);
  for(const b of document.querySelectorAll('.exit'))b.title=l.Close;
  const same=codes.every(c=>data.packs[c].count===p.count);
  el('progress').hidden=!same;
  set('progress',el('coverage').textContent);
  for(const b of el('choices').children){
    const c=b.dataset.code,active=c===selected;
    b.setAttribute('aria-pressed',String(active));
    b.lastChild.textContent=(c===system?'★  ':'')+c.toUpperCase()+
      (same?'':' · '+(100*data.packs[c].count/data.keys.length).toFixed(1)+'%')+(active?'  ✓':'');
  }
}
async function start(){
  const env=native?await native.startup():{locale:navigator.language,platform:'Web',arch:''};
  ({platform,arch}=env);version=env.version||version;
  system=detect(env.locale);
  const pref=read('locale',system);
  selected=codes.includes(pref)?pref:system;
  setupDialogs();
  el('q').oninput=()=>{search();window.scrollTo(0,0)};
  el('coffee').onclick=el('support').onclick=async event=>{
    if(!event.isTrusted)return;
    try{await native.support()}catch{el('supportUrl').hidden=false}
  };
  el('about').onclick=()=>{activate(tabs[0]);el('info').showModal();if(native&&!client)scan('detect')};
  for(const id of ['all','stars'])el(id).onclick=()=>{starred=id==='stars';search();window.scrollTo(0,0)};
  if(native){
    el('pin').hidden=el('client').hidden=false;
    el('pin').onclick=async()=>el('pin').setAttribute('aria-pressed',String(await native.pin(el('pin').getAttribute('aria-pressed')!=='true')));
    for(const id of ['detect','pick'])el(id).onclick=()=>scan(id);
    scan('detect');
  }
  document.addEventListener('keydown',e=>{
    if(el('info').open||el('picker').open||!(e.ctrlKey||e.metaKey)||e.altKey||e.shiftKey)return;
    if(e.code==='KeyK'||e.code==='KeyL'){
      e.preventDefault();window.scrollTo(0,0);
      if(e.code==='KeyK'){el('q').focus();el('q').select()}else el('lang').click();
    }
  });
  render();
}
const intro=el('intro');
function dismiss(event){
  if(event?.type==='pointerdown')event.preventDefault();
  intro.remove();
  document.removeEventListener('keydown',dismiss,true);
}
if(matchMedia('(prefers-reduced-motion: reduce)').matches)dismiss();
else{
  document.addEventListener('keydown',dismiss,true);
  intro.addEventListener('click',dismiss);
  intro.addEventListener('animationend',event=>{if(event.target===intro)dismiss()});
  setTimeout(dismiss,1600);
}
start();
