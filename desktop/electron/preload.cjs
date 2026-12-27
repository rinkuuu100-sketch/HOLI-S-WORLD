const { contextBridge, ipcRenderer } = require("electron");

contextBridge.exposeInMainWorld("holiDesktop", {
  getPlatform: () => ipcRenderer.invoke("holi:get-platform"),
  onEmergencyStop: (cb) => {
    const handler = () => cb();
    ipcRenderer.on("holi:emergency-stop", handler);
    return () => ipcRenderer.removeListener("holi:emergency-stop", handler);
  },
});
