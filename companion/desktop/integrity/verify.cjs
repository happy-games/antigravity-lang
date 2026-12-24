// Run this trusted copy with Node.js 18+ before opening an archive.
const fs=require('node:fs'),path=require('node:path'),crypto=require('node:crypto');
const key=Buffer.from('@@PUBLIC@@','base64');
const pin='@@HASH@@';
function requireMatch(value,message){ if(!value)throw Error(message); }
function hash(b){return crypto.createHash('sha256').update(b).digest('hex')}
async function fileHash(file){
  const h=crypto.createHash('sha256');
  for await (const part of fs.createReadStream(file))h.update(part);
  return h.digest('hex');
}
function load(root){
  const raw=fs.readFileSync(path.join(root,'release.json'));
  const sig=fs.readFileSync(path.join(root,'release.json.sig'));
  requireMatch(crypto.verify('sha256',raw,{key,format:'der',type:'spki',dsaEncoding:'ieee-p1363'},sig),'invalid signature');
  requireMatch(hash(raw)===pin,'unexpected release');
  return JSON.parse(raw);
}
async function checkTree(root,expected){
  const pending=new Map(Object.entries(expected));
  async function walk(dir,prefix){
    for (const entry of fs.readdirSync(dir,{withFileTypes:true})){
      const rel=prefix+entry.name;
      const file=path.join(dir,entry.name);
      if(entry.isDirectory()){
        // macOS includes empty .lproj directories. Validate every file and link inside.
        await walk(file,rel+'/');
        continue;
      }
      const rec=pending.get(rel);
      requireMatch(rec,'unexpected '+rel);
      if(entry.isSymbolicLink())requireMatch(rec.link===fs.readlinkSync(file),'link '+rel);
      else requireMatch(entry.isFile() && rec.sha256 && await fileHash(file)===rec.sha256,'changed '+rel);
      pending.delete(rel);
    }
  }
  requireMatch(fs.lstatSync(root).isDirectory(),'expected a clean extraction directory');
  await walk(root,'');
  requireMatch(!pending.size,'missing '+[...pending.keys()][0]);
}
async function run(){
  const [file,extracted]=process.argv.slice(2);
  requireMatch(file,'node Verify.cjs <zip> [clean-extraction-directory]');
  const index=load(__dirname);
  const name=path.basename(file);
  requireMatch(Object.hasOwn(index.files,name),'unknown file');
  const rec=index.files[name];
  requireMatch(fs.lstatSync(file).isFile() && fs.statSync(file).size===rec.bytes &&
    await fileHash(file)===rec.sha256,'size or SHA-256 mismatch');
  if(extracted){
    const inventory=fs.readFileSync(path.join(__dirname,name+'.files.json'));
    requireMatch(hash(inventory)===rec.inventory,'invalid inventory');
    await checkTree(extracted,JSON.parse(inventory));
  }
  console.log('PASS',name,extracted?'archive + extracted files':'archive');
}
run().catch(err=>{ console.error('FAIL:',err.message);process.exitCode=1; });
