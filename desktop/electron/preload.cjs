const { contextBridge, ipcRenderer } = require("electron");

contextBridge.exposeInMainWorld("holiDesktop", {
  getPlatform: () => ipcRenderer.invoke("holi:get-platform"),
  setWindowMode: (mode) => ipcRenderer.invoke("holi:set-window-mode", mode),
  togglePin: () => ipcRenderer.invoke("holi:toggle-pin"),
  setOverlay: (enabled) => ipcRenderer.invoke("holi:set-overlay", Boolean(enabled)),
  sendOverlayState: (payload) => ipcRenderer.send("holi:overlay-state", payload),
  sendOverlayLip: (payload) => ipcRenderer.send("holi:overlay-lip", payload),
  controlOverlay: (payload) => ipcRenderer.send("holi:overlay-control", payload),
  onOverlayAction: (cb) => {
    const handler = (_ev, action) => cb(action);
    ipcRenderer.on("holi:overlay-action", handler);
    return () => ipcRenderer.removeListener("holi:overlay-action", handler);
  },
  onEmergencyStop: (cb) => {
    const handler = () => cb();
    ipcRenderer.on("holi:emergency-stop", handler);
    return () => ipcRenderer.removeListener("holi:emergency-stop", handler);
  },
  onToggleVoice: (cb) => {
    const handler = () => cb();
    ipcRenderer.on("holi:toggle-voice", handler);
    return () => ipcRenderer.removeListener("holi:toggle-voice", handler);
  },
  onToggleMute: (cb) => {
    const handler = () => cb();
    ipcRenderer.on("holi:toggle-mute", handler);
    return () => ipcRenderer.removeListener("holi:toggle-mute", handler);
  },
});
