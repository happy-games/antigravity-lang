const {contextBridge,ipcRenderer}=require('electron');
contextBridge.exposeInMainWorld('companion',{
  support:()=>ipcRenderer.invoke('support'),
  startup:()=>ipcRenderer.invoke('startup'),
  pin:enabled=>ipcRenderer.invoke('pin',enabled),
  detect:()=>ipcRenderer.invoke('detect'),
  pick:()=>ipcRenderer.invoke('pick')
});
