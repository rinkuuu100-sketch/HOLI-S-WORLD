const { contextBridge, ipcRenderer } = require("electron");

contextBridge.exposeInMainWorld("holiOverlay", {
  onState: (cb) => {
    const handler = (_ev, payload) => cb(payload);
    ipcRenderer.on("holi:overlay-state", handler);
    return () => ipcRenderer.removeListener("holi:overlay-state", handler);
  },
  sendAction: (action) => ipcRenderer.send("holi:overlay-action", action),
});
