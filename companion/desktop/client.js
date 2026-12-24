// Use Electron's transparent ASAR reader. No client process, script or plugin is loaded.
const path = require('node:path');
const fs = require('node:fs');

function identify(root, os = process.platform) {
  try {
    const mac = os === 'darwin';
    const base = mac ? path.join(root,'Contents') : root;
    const candidates = mac ? ['MacOS/Antigravity'] : os === 'win32' ? ['Antigravity.exe'] : ['antigravity','Antigravity'];
    const resources = path.join(base, mac ? 'Resources' : 'resources','app.asar');
    if (!candidates.some(exe => fs.statSync(path.join(base,exe),{throwIfNoEntry:false})?.isFile())) return null;
    const manifest = path.join(resources,'package.json');
    if (fs.statSync(manifest).size > 1048576) return null;
    const meta = JSON.parse(fs.readFileSync(manifest,'utf8'));
    if (meta.name !== 'antigravity' || meta.main !== 'dist/main.js' ||
        typeof meta.version !== 'string' || !/^\d+\.\d+\.\d+$/.test(meta.version) ||
        !fs.statSync(path.join(resources,'dist/main.js')).isFile()) return null;
    return {version:meta.version, root};
  } catch { return null; }
}

function roots(home, env = process.env, os = process.platform) {
  if (os==='darwin') return ['/Applications/Antigravity.app',path.join(home,'Applications/Antigravity.app')];
  if (os==='linux') return ['/opt/Antigravity','/opt/antigravity','/usr/lib/antigravity','/usr/share/antigravity',
    path.join(home,'.local/share/Antigravity'),path.join(home,'.local/opt/antigravity')];
  const bases = [env.LOCALAPPDATA,env.ProgramFiles,env.ProgramW6432,env['ProgramFiles(x86)']].filter(Boolean);
  return [...new Set(bases.flatMap(base=>['Programs','Google','Programs/Google',''].map(dir=>path.join(base,dir,'Antigravity'))))];
}

function discover(home) {
  const found=[];
  for (const root of roots(home)) {
    const result=identify(root);
    if(result)found.push(result);
  }
  return found;
}
module.exports={identify,roots,discover};
