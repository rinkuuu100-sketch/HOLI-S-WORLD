const { contextBridge, ipcRenderer } = require("electron");

const sub = (channel, cb) => {
  const handler = (_ev, payload) => cb(payload);
  ipcRenderer.on(channel, handler);
  return () => ipcRenderer.removeListener(channel, handler);
};

contextBridge.exposeInMainWorld("holiOverlay", {
  onState: (cb) => sub("holi:overlay-state", cb),
  onLip: (cb) => sub("holi:overlay-lip", cb),
  onControl: (cb) => sub("holi:overlay-control", cb),
  onExpression: (cb) => sub("holi:overlay-expression", cb),
  onSpeakText: (cb) => sub("holi:overlay-speak-text", cb),
  onStopSpeak: (cb) => sub("holi:overlay-stop-speak", cb),
  onHairSway: (cb) => sub("holi:overlay-hair-sway", cb),
  onCustomize: (cb) => sub("holi:overlay-customize", cb),
  onOrbitCustomize: (cb) => sub("holi:overlay-orbit-customize", cb),
  onLookTarget: (cb) => sub("holi:overlay-look-target", cb),
  onContextMood: (cb) => sub("holi:overlay-context-mood", cb),
  onGazeState: (cb) => sub("holi:gaze-state", cb),
  notifyExpression: (expr, source) => ipcRenderer.send("holi:detected-expression", { expression: expr, source }),
  getSysStats: () => ipcRenderer.invoke("holi:sys-stats"),
  sendAction: (action) => ipcRenderer.send("holi:overlay-action", action),
  setSize: (sizeOrCfg) => ipcRenderer.send("holi:resize-overlay", sizeOrCfg),
  setIgnoreMouseEvents: (ignore) => ipcRenderer.send("holi:set-ignore-mouse", Boolean(ignore)),
  autoPosition: (stateKey) => ipcRenderer.send("holi:auto-position-overlay", String(stateKey || "idle")),
  moveTo: (x, y) => ipcRenderer.send("holi:move-overlay", { x, y }),
  moveNextMonitor: () => ipcRenderer.send("holi:move-overlay-monitor"),
  onToggleMute: (cb) => sub("holi:toggle-mute", () => cb()),
  pickVrm: () => ipcRenderer.invoke("holi:pick-vrm"),
  saveVrm: (name, bytes) => ipcRenderer.invoke("holi:save-vrm", { name, bytes }),
  loadVrm: () => ipcRenderer.invoke("holi:load-vrm"),
  clearVrm: () => ipcRenderer.invoke("holi:clear-vrm"),
});
