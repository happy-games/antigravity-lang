const assert=require('node:assert/strict');
const fs=require('node:fs');
const path=require('node:path');
const {identify,roots}=require('./client');
const base=process.argv[2];
for(const os of ['win32','linux','darwin']){
  const root=path.join(base,os);
  const dir=os==='darwin'?path.join(root,'Contents'):root;
  const exe=path.join(dir,{win32:'Antigravity.exe',linux:'antigravity',darwin:'MacOS/Antigravity'}[os]);
  const pkg=path.join(dir,os==='darwin'?'Resources':'resources','app.asar');
  fs.mkdirSync(path.dirname(exe),{recursive:true});
  fs.mkdirSync(path.join(pkg,'dist'),{recursive:true});
  fs.writeFileSync(exe,'fixture');
  const manifest=path.join(pkg,'package.json');
  const app={name:'antigravity',version:'2.42.0',main:'dist/main.js'};
  fs.writeFileSync(manifest,JSON.stringify(app));
  assert.equal(identify(root,os),null);
  fs.writeFileSync(path.join(pkg,'dist/main.js'),'throw new Error("must never load client code")');
  assert.deepEqual(identify(root,os),{version:app.version,root});
  for(const wrong of ['bad json',JSON.stringify({...app,name:'other'}),JSON.stringify({...app,version:'bad'})]){
    fs.writeFileSync(manifest,wrong);
    assert.equal(identify(root,os),null);
  }
  assert.ok(roots(base,{LOCALAPPDATA:base},os).length);
}
console.log('client fixtures passed');
