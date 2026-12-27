const { contextBridge, ipcRenderer } = require("electron");

contextBridge.exposeInMainWorld("holiDesktop", {
  getPlatform: () => ipcRenderer.invoke("holi:get-platform"),
  setWindowMode: (mode) => ipcRenderer.invoke("holi:set-window-mode", mode),
  togglePin: () => ipcRenderer.invoke("holi:toggle-pin"),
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
});
