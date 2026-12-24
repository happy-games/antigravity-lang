const {app,BrowserWindow,dialog,ipcMain,Menu,session,shell}=require('electron');
const path=require('node:path');
const {pathToFileURL}=require('node:url');
const {discover,identify}=require('./client');
const page=path.join(__dirname,'index.html');
app.setName('Antigravity Lang Companion');
let window;
function create(){
  window=new BrowserWindow({
    width:880,height:720,minWidth:380,minHeight:440,backgroundColor:'#101019',
    icon:path.join(__dirname,'icon.png'),show:false,
    webPreferences:{preload:path.join(__dirname,'preload.js'),contextIsolation:true,
      sandbox:true,nodeIntegration:false,webviewTag:false,devTools:false}
  });
  window.webContents.setWindowOpenHandler(()=>({action:'deny'}));
  window.webContents.on('will-navigate',e=>e.preventDefault());
  window.once('ready-to-show',()=>window?.show());
  window.on('closed',()=>{window=null});
  window.loadFile(page);
}
function handle(channel,fn) {
  ipcMain.handle(channel,(e,...args)=>{
    if(!window || e.sender!==window.webContents || e.senderFrame!==window.webContents.mainFrame ||
       e.senderFrame.url!==pathToFileURL(page).href) throw new Error('Unexpected sender');
    return fn(...args);
  });
}
app.whenReady().then(()=>{
  session.defaultSession.setPermissionRequestHandler((_wc,_permission,reply)=>reply(false));
  session.defaultSession.setPermissionCheckHandler(()=>false);
  session.defaultSession.webRequest.onBeforeRequest({urls:['http://*/*','https://*/*']},(_details,cb)=>cb({cancel:true}));
  Menu.setApplicationMenu(process.platform==='darwin'?Menu.buildFromTemplate([
    {role:'appMenu'},{role:'editMenu'},{role:'windowMenu'}]):null);
  handle('startup',()=>({locale:app.getPreferredSystemLanguages()[0]||app.getLocale(),
      version:app.getVersion(),platform:process.platform,arch:process.arch}));
  handle('support',()=>shell.openExternal('https://ko-fi.com/I4B52D1290'));
  handle('pin',enabled=>{window.setAlwaysOnTop(enabled===true);return window.isAlwaysOnTop()});
  handle('detect',()=>discover(app.getPath('home')));
  handle('pick',async()=>{
    const mac=process.platform==='darwin';
    const result=await dialog.showOpenDialog(window,{properties:[mac?'openFile':'openDirectory'],
      ...(mac?{filters:[{name:'Antigravity',extensions:['app']}]}:{})});
    if(result.canceled)return null;
    return [identify(result.filePaths[0])].filter(Boolean);
  });
  create();
  app.on('activate',()=>{if(!window)create()});
});
app.on('window-all-closed',()=>{if(process.platform!=='darwin')app.quit()});
