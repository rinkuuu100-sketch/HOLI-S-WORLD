const { contextBridge, ipcRenderer } = require("electron");

contextBridge.exposeInMainWorld("holiOverlay", {
  onState: (cb) => {
    const handler = (_ev, payload) => cb(payload);
    ipcRenderer.on("holi:overlay-state", handler);
    return () => ipcRenderer.removeListener("holi:overlay-state", handler);
  },
  onLip: (cb) => {
    const handler = (_ev, payload) => cb(payload);
    ipcRenderer.on("holi:overlay-lip", handler);
    return () => ipcRenderer.removeListener("holi:overlay-lip", handler);
  },
  onControl: (cb) => {
    const handler = (_ev, payload) => cb(payload);
    ipcRenderer.on("holi:overlay-control", handler);
    return () => ipcRenderer.removeListener("holi:overlay-control", handler);
  },
  getSysStats: () => ipcRenderer.invoke("holi:sys-stats"),
  sendAction: (action) => ipcRenderer.send("holi:overlay-action", action),
  setSize: (sizeOrCfg) => ipcRenderer.send("holi:resize-overlay", sizeOrCfg),
  setIgnoreMouseEvents: (ignore) => ipcRenderer.send("holi:set-ignore-mouse", Boolean(ignore)),
  autoPosition: (stateKey) => ipcRenderer.send("holi:auto-position-overlay", String(stateKey || "idle")),
  moveTo: (x, y) => ipcRenderer.send("holi:move-overlay", { x, y }),
  moveNextMonitor: () => ipcRenderer.send("holi:move-overlay-monitor"),
  onToggleMute: (cb) => {
    const handler = () => cb();
    ipcRenderer.on("holi:toggle-mute", handler);
    return () => ipcRenderer.removeListener("holi:toggle-mute", handler);
  },
  pickVrm: () => ipcRenderer.invoke("holi:pick-vrm"),
  saveVrm: (name, bytes) => ipcRenderer.invoke("holi:save-vrm", { name, bytes }),
  loadVrm: () => ipcRenderer.invoke("holi:load-vrm"),
  clearVrm: () => ipcRenderer.invoke("holi:clear-vrm"),
});
