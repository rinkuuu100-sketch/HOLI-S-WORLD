const { contextBridge, ipcRenderer } = require("electron");

const sub = (channel, cb) => {
  const handler = (_ev, payload) => cb(payload);
  ipcRenderer.on(channel, handler);
  return () => ipcRenderer.removeListener(channel, handler);
};

contextBridge.exposeInMainWorld("holiDesktop", {
  getPlatform: () => ipcRenderer.invoke("holi:get-platform"),
  setWindowMode: (mode) => ipcRenderer.invoke("holi:set-window-mode", mode),
  togglePin: () => ipcRenderer.invoke("holi:toggle-pin"),
  setOverlay: (enabled) => ipcRenderer.invoke("holi:set-overlay", Boolean(enabled)),
  setKeepAliveOnClose: (enabled) => ipcRenderer.invoke("holi:set-keep-alive", Boolean(enabled)),
  setAutoStart: (enabled) => ipcRenderer.invoke("holi:set-auto-start", Boolean(enabled)),
  toggleOverlayBrowser: (opts) => ipcRenderer.invoke("holi:overlay-browser-toggle", opts || {}),
  openExternal: (url) => ipcRenderer.invoke("holi:open-external", String(url || "")),
  pickBackupDir: () => ipcRenderer.invoke("holi:pick-backup-dir"),
  showNotification: (title, body) => ipcRenderer.invoke("holi:show-notification", { title, body }),
  setGazeMode: (mode, idleMs) => ipcRenderer.send("holi:set-gaze-mode", { mode, idleMs }),
  sendOverlayState: (payload) => ipcRenderer.send("holi:overlay-state", payload),
  sendOverlayLip: (payload) => ipcRenderer.send("holi:overlay-lip", payload),
  controlOverlay: (payload) => ipcRenderer.send("holi:overlay-control", payload),
  sendOverlayExpression: (payload) => ipcRenderer.send("holi:overlay-expression", payload),
  sendOverlaySpeakText: (payload) => ipcRenderer.send("holi:overlay-speak-text", payload),
  sendOverlayStopSpeak: () => ipcRenderer.send("holi:overlay-stop-speak"),
  sendOverlayHairSway: (payload) => ipcRenderer.send("holi:overlay-hair-sway", payload),
  sendOverlayCustomize: (payload) => ipcRenderer.send("holi:overlay-customize", payload),
  sendOverlayOrbitCustomize: (payload) => ipcRenderer.send("holi:overlay-orbit-customize", payload),
  sendOverlayLookTarget: (payload) => ipcRenderer.send("holi:overlay-look-target", payload),
  sendOverlayContextMood: (payload) => ipcRenderer.send("holi:overlay-context-mood", payload),
  onDetectedExpression: (cb) => sub("holi:detected-expression", cb),
  onGazeState: (cb) => sub("holi:gaze-state", cb),
  onOverlayAction: (cb) => sub("holi:overlay-action", cb),
  onEmergencyStop: (cb) => sub("holi:emergency-stop", () => cb()),
  onToggleVoice: (cb) => sub("holi:toggle-voice", () => cb()),
  onToggleMute: (cb) => sub("holi:toggle-mute", () => cb()),
  onShortcutAction: (cb) => sub("holi:shortcut-action", cb),
});
