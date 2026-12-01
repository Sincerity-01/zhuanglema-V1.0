const { contextBridge, ipcRenderer } = require("electron");

function subscribe(channel, callback) {
  const handler = (_event, payload) => callback(payload);
  ipcRenderer.on(channel, handler);
  return () => ipcRenderer.removeListener(channel, handler);
}

contextBridge.exposeInMainWorld("zlm", {
  getPlatform: () => ipcRenderer.invoke("app:platform"),
  getConfig: () => ipcRenderer.invoke("config:get"),
  setConfig: (patch) => ipcRenderer.invoke("config:set", patch),
  openExternal: (url) => ipcRenderer.invoke("shell:open", url),
  runInstall: (payload) => ipcRenderer.invoke("install:run", payload),
  cancelInstall: (runId) => ipcRenderer.invoke("install:cancel", runId),
  onInstallLog: (cb) => subscribe("install:log", cb),
  onInstallDone: (cb) => subscribe("install:done", cb),
});
