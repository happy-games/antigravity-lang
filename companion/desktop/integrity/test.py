"""Run after release.py finish. Never run sample code from the archive."""
import shutil, subprocess, tempfile, zipfile
from pathlib import Path
from release import OUT
with tempfile.TemporaryDirectory() as tmp:
    d = Path(tmp)
    archive = next(OUT.glob('*Windows-x64.zip'))
    for name in ['release.json','release.json.sig','Verify.cjs',archive.name+'.files.json']:
        shutil.copy(OUT/name,d/name)
    def test(path,expected,*args):
        result = subprocess.run(['node',d/'Verify.cjs',path,*args],capture_output=True,text=True)
        print(result.stdout.strip() or result.stderr.strip())
        if (result.returncode==0)!=(expected=='PASS') or expected not in result.stdout+result.stderr:
            raise RuntimeError(expected)
    test(archive,'PASS')
    for name in ['release.json','release.json.sig']:
        p = d/name
        data = p.read_bytes()
        p.write_bytes(bytes([data[0]^1])+data[1:])
        test(archive,'invalid signature')
        p.write_bytes(data)
    src = next(OUT.glob('*Source.zip'))
    bad = d/src.name
    data = src.read_bytes()
    bad.write_bytes(data[:-1]+bytes([data[-1]^1]))
    test(bad,'mismatch')
    tree = d/'extract'
    with zipfile.ZipFile(archive) as z:
        z.extractall(tree)
    test(archive,'PASS',tree)
    extra = tree/'added.dll'
    extra.write_bytes(b'test')
    test(archive,'unexpected',tree)
    extra.unlink()
    main = tree/'Antigravity Lang/resources/app/main.js'
    main.write_bytes(b'test')
    test(archive,'changed',tree)
    main.unlink()
    test(archive,'missing',tree)
    (d/(archive.name+'.files.json')).write_bytes(b'{}')
    test(archive,'invalid inventory',tree)
    subprocess.run(['node','-e',r"""
const fs=require('fs'),vm=require('vm'),assert=require('assert');
const env={document:{documentElement:{},getElementById:id=>nodes[id]??={add(){},dataset:{}}},
 navigator:{language:'zh-CN'},Option:class{},atob,TextDecoder,crypto:require('crypto').webcrypto};
const nodes={};
const html=fs.readFileSync(process.argv[1],'utf8');
const js=html.split('<script>')[1].split('</script>')[0].replace('init();','');
const data=fs.readFileSync(process.argv[2]);
const name=require('path').basename(process.argv[2]);
async function run(){
 const c=vm.createContext(env),ev=s=>vm.runInContext(s,c);
 ev(js);
 await ev('init()');
 assert.equal(ev('phase'),'ready');
 for(const lang of ev('Object.keys(messages)')){
  nodes.lang.value=lang;ev('render()');assert(nodes.title.textContent);
 }
 for(const expected of ['pass','fail']){
  await ev('check')(new (require('buffer').File)([data],name));
  assert.equal(ev('phase'),expected);
  data[0]^=1;
 }
 console.log('WebCrypto: 20 locales, pass + bit flip OK');
}
run().catch(e=>{console.error(e);process.exitCode=1});
""",OUT/'Verify.html',src],check=True)
