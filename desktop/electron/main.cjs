const {
  app,
  BrowserWindow,
  Menu,
  Notification,
  Tray,
  dialog,
  globalShortcut,
  ipcMain,
  nativeImage,
  screen,
  session,
  shell,
} = require("electron");
const path = require("node:path");
const { spawn } = require("node:child_process");
const fs = require("node:fs");

let mainWindow = null;
let overlayWindow = null;
let overlayBrowserWindow = null;
let tray = null;
let backendProcess = null;
let isPinned = false;
let isQuitting = false;
let keepOverlayAliveOnClose = true;

let gazeMode = "auto"; // "off" | "cursor" | "eye" | "auto"
let autoGazeIdleMs = 2500;
let gazeTimer = null;
let lastCursor = { x: 0, y: 0 };
let lastMoveAt = 0;
let activeGazeSource = "eye";
let lastReportedGazeKey = "";

const BACKEND_PORT = process.env.HOLI_PORT || "8765";
const BACKEND_URL = `http://127.0.0.1:${BACKEND_PORT}`;
const ICON_PATH = path.join(__dirname, "assets", "holi-icon.ico");
const LOGO_PATH = path.join(__dirname, "assets", "holi-logo.png");
const COMPACT_SIZE = { width: 1220, height: 800 };
const EXPANDED_SIZE = { width: 1400, height: 880 };

function getAppIcon() {
  const fp = process.platform === "win32" && fs.existsSync(ICON_PATH) ? ICON_PATH : LOGO_PATH;
  return fs.existsSync(fp) ? nativeImage.createFromPath(fp) : undefined;
}

function startBackendIfBundled() {
  const bundledExe = path.join(process.resourcesPath, "backend", "holi-backend.exe");
  if (app.isPackaged && fs.existsSync(bundledExe) && !backendProcess) {
    backendProcess = spawn(bundledExe, [], {
      env: { ...process.env, HOLI_HOST: "127.0.0.1", HOLI_PORT: BACKEND_PORT },
      windowsHide: true,
      stdio: "ignore",
    });
    // Lightweight backend crash watchdog — restarts automatically if killed unexpectedly
    backendProcess.on("exit", () => {
      backendProcess = null;
      if (!isQuitting) {
        setTimeout(() => startBackendIfBundled(), 2000);
      }
    });
  }
}

async function waitForBackend(timeoutMs = 12000) {
  const deadline = Date.now() + timeoutMs;
  while (Date.now() < deadline) {
    try {
      const res = await fetch(`${BACKEND_URL}/api/status`);
      if (res.ok) return true;
    } catch {}
    await new Promise((r) => setTimeout(r, 250));
  }
  return false;
}

function emitGazeState() {
  const key = `${gazeMode}:${activeGazeSource}`;
  if (key === lastReportedGazeKey) return;
  lastReportedGazeKey = key;
  const payload = { mode: gazeMode, activeSource: activeGazeSource, idleMs: Date.now() - lastMoveAt };
  if (mainWindow && !mainWindow.isDestroyed()) mainWindow.webContents.send("holi:gaze-state", payload);
  if (overlayWindow && !overlayWindow.isDestroyed()) overlayWindow.webContents.send("holi:gaze-state", payload);
}

function startOrUpdateGazeWatcher() {
  if (gazeTimer) {
    clearInterval(gazeTimer);
    gazeTimer = null;
  }
  if (gazeMode === "off" || gazeMode === "eye") {
    activeGazeSource = gazeMode === "eye" ? "eye" : "off";
    emitGazeState();
    return;
  }
  lastMoveAt = Date.now();
  gazeTimer = setInterval(() => {
    if (!overlayWindow || overlayWindow.isDestroyed()) return;
    const pt = screen.getCursorScreenPoint();
    const dist = Math.hypot(pt.x - lastCursor.x, pt.y - lastCursor.y);
    if (dist > 3) {
      lastCursor = { x: pt.x, y: pt.y };
      lastMoveAt = Date.now();
    }
    const idle = Date.now() - lastMoveAt;
    const shouldFollowCursor = gazeMode === "cursor" || (gazeMode === "auto" && idle < autoGazeIdleMs);
    activeGazeSource = shouldFollowCursor ? "cursor" : "eye";
    emitGazeState();

    if (shouldFollowCursor) {
      const b = overlayWindow.getBounds();
      const cx = b.x + b.width / 2;
      const cy = b.y + b.height / 2;
      const nx = Math.max(-1, Math.min(1, (pt.x - cx) / 420));
      const ny = Math.max(-1, Math.min(1, (pt.y - cy) / 320));
      overlayWindow.webContents.send("holi:overlay-look-target", { x: nx, y: ny, source: "cursor" });
    }
  }, 33);
}

let autoPosTimer = null;
function stopAutoPosAnim() {
  if (autoPosTimer) {
    clearInterval(autoPosTimer);
    autoPosTimer = null;
  }
}

function animateOverlayTo(targetX, targetY, durationMs = 380) {
  if (!overlayWindow || overlayWindow.isDestroyed()) return;
  stopAutoPosAnim();
  const startBounds = overlayWindow.getBounds();
  const sx = startBounds.x;
  const sy = startBounds.y;
  const dx = Math.round(targetX) - sx;
  const dy = Math.round(targetY) - sy;
  if (Math.abs(dx) < 3 && Math.abs(dy) < 3) {
    overlayWindow.setPosition(Math.round(targetX), Math.round(targetY));
    return;
  }
  const t0 = Date.now();
  autoPosTimer = setInterval(() => {
    if (!overlayWindow || overlayWindow.isDestroyed()) {
      stopAutoPosAnim();
      return;
    }
    const p = Math.min(1, (Date.now() - t0) / durationMs);
    const ease = 1 - Math.pow(1 - p, 3);
    overlayWindow.setPosition(Math.round(sx + dx * ease), Math.round(sy + dy * ease));
    if (p >= 1) stopAutoPosAnim();
  }, 16);
}

function loadAppPage(win, hash = "") {
  const devUrl = process.env.HOLI_DEV_URL;
  if (devUrl) {
    win.loadURL(hash ? `${devUrl}#${hash}` : devUrl);
  } else {
    const distHtml = path.join(__dirname, "..", "dist", "index.html");
    if (fs.existsSync(distHtml)) {
      win.loadFile(distHtml, hash ? { hash } : undefined);
    } else {
      win.loadURL(hash ? `${BACKEND_URL}/#${hash}` : BACKEND_URL);
    }
  }
}

function createOverlayWindow() {
  if (overlayWindow && !overlayWindow.isDestroyed()) {
    overlayWindow.show();
    return overlayWindow;
  }
  const primaryDisplay = screen.getPrimaryDisplay();
  const wa = primaryDisplay.workArea;
  const initW = 220;
  const initH = 220;

  overlayWindow = new BrowserWindow({
    width: initW,
    height: initH,
    x: Math.max(wa.x, wa.x + wa.width - initW - 18),
    y: Math.max(wa.y, wa.y + wa.height - initH - 60),
    icon: getAppIcon(),
    transparent: true,
    frame: false,
    alwaysOnTop: true,
    resizable: false,
    skipTaskbar: true,
    hasShadow: false,
    roundedCorners: false,
    thickFrame: false,
    backgroundColor: "#00000000",
    webPreferences: {
      preload: path.join(__dirname, "overlay-preload.cjs"),
      contextIsolation: true,
      nodeIntegration: false,
      backgroundThrottling: false,
    },
  });
  overlayWindow.setBackgroundColor("#00000000");
  overlayWindow.setAlwaysOnTop(true, "screen-saver");
  overlayWindow.loadFile(path.join(__dirname, "overlay.html"));
  overlayWindow.on("closed", () => {
    stopAutoPosAnim();
    overlayWindow = null;
  });
  startOrUpdateGazeWatcher();
  return overlayWindow;
}

function ensureOverlayBrowserWindow(show = false, query = "") {
  if (!overlayBrowserWindow || overlayBrowserWindow.isDestroyed()) {
    const bw = 420;
    const bh = 540;
    const anchor = overlayWindow && !overlayWindow.isDestroyed() ? overlayWindow.getBounds() : null;
    const disp = anchor ? screen.getDisplayMatching(anchor) : screen.getPrimaryDisplay();
    const wa = disp.workArea;
    let x = wa.x + wa.width - bw - 26;
    let y = wa.y + wa.height - bh - 70;
    if (anchor) {
      x = anchor.x - bw - 14 >= wa.x + 8 ? anchor.x - bw - 14 : Math.min(wa.x + wa.width - bw - 8, anchor.x + anchor.width + 14);
      y = Math.max(wa.y + 8, Math.min(wa.y + wa.height - bh - 12, anchor.y + anchor.height - bh));
    }
    overlayBrowserWindow = new BrowserWindow({
      width: bw,
      height: bh,
      x: Math.round(x),
      y: Math.round(y),
      icon: getAppIcon(),
      frame: false,
      transparent: false,
      backgroundColor: "#090d14",
      alwaysOnTop: true,
      skipTaskbar: true,
      resizable: true,
      show: false,
      webPreferences: {
        preload: path.join(__dirname, "preload.cjs"),
        contextIsolation: true,
        nodeIntegration: false,
        backgroundThrottling: false,
      },
    });
    loadAppPage(overlayBrowserWindow, "mini-browser");
    overlayBrowserWindow.on("close", (ev) => {
      if (!isQuitting) {
        ev.preventDefault();
        overlayBrowserWindow.hide();
      }
    });
    overlayBrowserWindow.on("closed", () => {
      overlayBrowserWindow = null;
    });
  }
  if (show) {
    overlayBrowserWindow.show();
    overlayBrowserWindow.focus();
    if (query) {
      overlayBrowserWindow.webContents.send("holi:shortcut-action", { action: "mini_browser_search", query });
    }
  }
  return overlayBrowserWindow;
}

function showMainWindow(maximize = false) {
  if (!mainWindow || mainWindow.isDestroyed()) createWindow();
  if (mainWindow.isMinimized()) mainWindow.restore();
  mainWindow.show();
  if (maximize && !mainWindow.isMaximized()) mainWindow.maximize();
  mainWindow.focus();
}

function createWindow() {
  mainWindow = new BrowserWindow({
    width: COMPACT_SIZE.width,
    height: COMPACT_SIZE.height,
    minWidth: 420,
    minHeight: 560,
    icon: getAppIcon(),
    backgroundColor: "#090d14",
    title: "Holi (होली)",
    autoHideMenuBar: true,
    alwaysOnTop: isPinned,
    webPreferences: {
      preload: path.join(__dirname, "preload.cjs"),
      contextIsolation: true,
      nodeIntegration: false,
      backgroundThrottling: false,
    },
  });

  loadAppPage(mainWindow);

  // Close Main Window -> Hide to Background & Keep Floating Companion Overlay Alive!
  mainWindow.on("close", (ev) => {
    if (!isQuitting && keepOverlayAliveOnClose) {
      ev.preventDefault();
      mainWindow.hide();
      if (!overlayWindow || overlayWindow.isDestroyed()) createOverlayWindow();
      return;
    }
  });

  mainWindow.on("closed", () => {
    mainWindow = null;
  });
}

function createSystemTray() {
  if (tray) return;
  const icon = getAppIcon();
  if (!icon) return;
  tray = new Tray(icon);
  tray.setToolTip("Holi (होली) — AI Companion");
  const menu = Menu.buildFromTemplate([
    { label: "Open Holi Studio", click: () => showMainWindow(false) },
    {
      label: "Show / Hide Companion Overlay",
      click: () => {
        if (overlayWindow && !overlayWindow.isDestroyed() && overlayWindow.isVisible()) {
          overlayWindow.hide();
        } else {
          createOverlayWindow().show();
        }
      },
    },
    {
      label: "Toggle Mini-Browser",
      click: () => {
        const bw = ensureOverlayBrowserWindow(false);
        if (bw.isVisible()) bw.hide();
        else bw.show();
      },
    },
    {
      label: "Open Notepad",
      click: () => {
        showMainWindow(false);
        mainWindow?.webContents.send("holi:overlay-action", "toggle-notes");
      },
    },
    {
      label: "Quick Screenshot",
      click: () => mainWindow?.webContents.send("holi:shortcut-action", { action: "screenshot" }),
    },
    {
      label: "Toggle Mic Mute",
      click: () => {
        mainWindow?.webContents.send("holi:toggle-mute");
        overlayWindow?.webContents.send("holi:toggle-mute");
      },
    },
    { type: "separator" },
    {
      label: "Quit Holi",
      click: () => {
        isQuitting = true;
        app.quit();
      },
    },
  ]);
  tray.setContextMenu(menu);
  tray.on("double-click", () => showMainWindow(false));
}

app.whenReady().then(async () => {
  // Silent local auto-grant for Holi's own renderer (zero repeated camera/mic popups!)
  const allowedOrigin = (origin = "") =>
    !origin || origin.startsWith("file://") || origin.startsWith("http://127.0.0.1") || origin.startsWith("http://localhost");
  session.defaultSession.setPermissionCheckHandler((wc, permission, requestingOrigin) => {
    const okOrigin = allowedOrigin(requestingOrigin || wc?.getURL?.() || "");
    return okOrigin && ["media", "videoCapture", "audioCapture", "clipboard-read"].includes(permission);
  });
  session.defaultSession.setPermissionRequestHandler((wc, permission, callback) => {
    const okOrigin = allowedOrigin(wc?.getURL?.() || "");
    callback(okOrigin && ["media", "videoCapture", "audioCapture", "clipboard-read", "mediaKeySystem"].includes(permission));
  });

  startBackendIfBundled();
  if (app.isPackaged) await waitForBackend(12000);
  createWindow();
  createOverlayWindow();
  createSystemTray();

  // Global Hotkeys
  globalShortcut.register("Alt+Space", () => {
    showMainWindow(false);
    mainWindow?.webContents.send("holi:shortcut-action", { action: "spotlight" });
  });
  globalShortcut.register("CommandOrControl+Shift+Space", () => {
    showMainWindow(false);
    mainWindow?.webContents.send("holi:toggle-voice");
  });
  globalShortcut.register("CommandOrControl+Shift+M", () => {
    mainWindow?.webContents.send("holi:toggle-mute");
    overlayWindow?.webContents.send("holi:toggle-mute");
  });
  globalShortcut.register("CommandOrControl+Shift+N", () => {
    showMainWindow(false);
    mainWindow?.webContents.send("holi:overlay-action", "toggle-notes");
  });
  globalShortcut.register("CommandOrControl+Shift+V", () => {
    showMainWindow(false);
    mainWindow?.webContents.send("holi:shortcut-action", { action: "clipboard" });
  });
  globalShortcut.register("CommandOrControl+Alt+Space", () => {
    mainWindow?.webContents.send("holi:shortcut-action", { action: "dictation_toggle" });
  });
  globalShortcut.register("Alt+Shift+Q", () => {
    fetch(`${BACKEND_URL}/api/safety/kill`, { method: "POST" }).catch(() => {});
    mainWindow?.webContents.send("holi:emergency-stop");
  });

  // Core IPC Handlers
  ipcMain.handle("holi:get-platform", () => ({
    platform: process.platform,
    arch: process.arch,
    electron: process.versions.electron,
    backendUrl: BACKEND_URL,
  }));
  ipcMain.handle("holi:set-window-mode", (_ev, mode) => {
    if (!mainWindow) return false;
    const size = mode === "expanded" ? EXPANDED_SIZE : COMPACT_SIZE;
    mainWindow.setSize(size.width, size.height, true);
    mainWindow.center();
    return true;
  });
  ipcMain.handle("holi:toggle-pin", () => {
    isPinned = !isPinned;
    if (mainWindow) mainWindow.setAlwaysOnTop(isPinned);
    return isPinned;
  });
  ipcMain.handle("holi:set-overlay", (_ev, enabled) => {
    if (enabled) createOverlayWindow();
    else if (overlayWindow && !overlayWindow.isDestroyed()) overlayWindow.hide();
    return Boolean(enabled);
  });
  ipcMain.handle("holi:set-keep-alive", (_ev, enabled) => {
    keepOverlayAliveOnClose = Boolean(enabled);
    return keepOverlayAliveOnClose;
  });
  ipcMain.handle("holi:set-auto-start", (_ev, enabled) => {
    if (process.platform === "win32") {
      app.setLoginItemSettings({ openAtLogin: Boolean(enabled) });
    }
    return Boolean(enabled);
  });
  ipcMain.handle("holi:overlay-browser-toggle", (_ev, opts) => {
    const bw = ensureOverlayBrowserWindow(false);
    const shouldShow = typeof opts?.open === "boolean" ? opts.open : !bw.isVisible();
    if (shouldShow) ensureOverlayBrowserWindow(true, String(opts?.query || ""));
    else bw.hide();
    return { open: shouldShow };
  });
  ipcMain.handle("holi:open-external", (_ev, url) => {
    if (/^https?:\/\//i.test(String(url || ""))) {
      shell.openExternal(String(url));
      return true;
    }
    return false;
  });
  ipcMain.handle("holi:pick-backup-dir", async () => {
    const res = await dialog.showOpenDialog(mainWindow || undefined, {
      title: "Select Google Drive or Backup Folder",
      properties: ["openDirectory", "createDirectory"],
    });
    if (res.canceled || !res.filePaths?.length) return { ok: false, canceled: true };
    return { ok: true, path: res.filePaths[0] };
  });
  ipcMain.handle("holi:show-notification", (_ev, payload) => {
    if (Notification.isSupported()) {
      new Notification({ title: String(payload?.title || "Holi"), body: String(payload?.body || ""), icon: getAppIcon() }).show();
    }
    return true;
  });

  // Gaze Mode IPC
  ipcMain.on("holi:set-gaze-mode", (_ev, payload) => {
    if (payload?.mode && ["off", "cursor", "eye", "auto"].includes(payload.mode)) {
      gazeMode = payload.mode;
    }
    if (typeof payload?.idleMs === "number" && payload.idleMs >= 500) {
      autoGazeIdleMs = payload.idleMs;
    }
    startOrUpdateGazeWatcher();
  });

  // Overlay Relay Channels
  const relayToOverlay = [
    "holi:overlay-state",
    "holi:overlay-lip",
    "holi:overlay-control",
    "holi:overlay-expression",
    "holi:overlay-speak-text",
    "holi:overlay-stop-speak",
    "holi:overlay-hair-sway",
    "holi:overlay-customize",
    "holi:overlay-orbit-customize",
    "holi:overlay-look-target",
    "holi:overlay-context-mood",
  ];
  for (const ch of relayToOverlay) {
    ipcMain.on(ch, (_ev, payload) => {
      if (overlayWindow && !overlayWindow.isDestroyed()) overlayWindow.webContents.send(ch, payload);
    });
  }
  ipcMain.on("holi:detected-expression", (_ev, payload) => {
    if (mainWindow && !mainWindow.isDestroyed()) mainWindow.webContents.send("holi:detected-expression", payload);
  });

  // Overlay Window Controls
  ipcMain.on("holi:set-ignore-mouse", (_ev, ignore) => {
    if (overlayWindow && !overlayWindow.isDestroyed()) {
      overlayWindow.setIgnoreMouseEvents(Boolean(ignore), { forward: true });
    }
  });
  ipcMain.on("holi:move-overlay", (_ev, pos) => {
    if (!overlayWindow || overlayWindow.isDestroyed()) return;
    stopAutoPosAnim();
    overlayWindow.setPosition(Math.round(pos?.x || 0), Math.round(pos?.y || 0));
  });
  ipcMain.on("holi:move-overlay-monitor", () => {
    if (!overlayWindow || overlayWindow.isDestroyed()) return;
    const displays = screen.getAllDisplays();
    if (displays.length < 2) return;
    const b = overlayWindow.getBounds();
    const cur = screen.getDisplayMatching(b);
    const nextIdx = (displays.findIndex((d) => d.id === cur.id) + 1) % displays.length;
    const wa = displays[nextIdx].workArea;
    animateOverlayTo(wa.x + wa.width - b.width - 18, wa.y + wa.height - b.height - 60);
  });
  ipcMain.on("holi:auto-position-overlay", (_ev, stateKey) => {
    if (!overlayWindow || overlayWindow.isDestroyed()) return;
    const b = overlayWindow.getBounds();
    const wa = screen.getDisplayMatching(b).workArea;
    const x = stateKey === "left" ? wa.x + 18 : wa.x + wa.width - b.width - 18;
    animateOverlayTo(x, wa.y + wa.height - b.height - 60);
  });
  ipcMain.on("holi:resize-overlay", (_ev, sizeArg) => {
    if (!overlayWindow || overlayWindow.isDestroyed()) return;
    const bounds = overlayWindow.getBounds();
    const wa = (screen.getDisplayMatching(bounds) || screen.getPrimaryDisplay()).workArea;
    const cfg = typeof sizeArg === "string" ? { sizeMode: sizeArg } : (sizeArg || {});
    const scalePct = Math.max(50, Math.min(220, Number(cfg.scalePct) || 100));
    const orbitPx = Math.round(196 * (scalePct / 100));
    const extraW = cfg.studioOpen ? Math.max(0, 290 - (orbitPx + 24)) : cfg.dockOpen ? Math.max(0, 266 - (orbitPx + 24)) : 0;
    const extraH = (cfg.studioOpen ? 310 : cfg.dockOpen ? 82 : 0) + (cfg.captionOpen ? 72 : 0);
    const w = Math.min(wa.width - 16, orbitPx + 24 + extraW);
    const h = Math.min(wa.height - 68, orbitPx + 24 + extraH);
    const nx = Math.max(wa.x + 8, Math.min(wa.x + wa.width - w - 12, bounds.x + bounds.width - w));
    const ny = Math.max(wa.y + 8, Math.min(wa.y + wa.height - h - 60, bounds.y + bounds.height - h));
    overlayWindow.setBounds({ x: Math.round(nx), y: Math.round(ny), width: Math.round(w), height: Math.round(h) }, false);
  });

  // Preserve VRM Avatar IPC
  const vrmFilePath = () => path.join(app.getPath("userData"), "holi-avatar.vrm");
  const vrmMetaPath = () => path.join(app.getPath("userData"), "holi-vrm-meta.json");
  ipcMain.handle("holi:pick-vrm", async () => {
    const owner = overlayWindow && !overlayWindow.isDestroyed() ? overlayWindow : mainWindow;
    const res = await dialog.showOpenDialog(owner || undefined, { title: "Select 3D VRM Avatar Model (.vrm)", filters: [{ name: "VRM 3D Avatar", extensions: ["vrm"] }], properties: ["openFile"] });
    if (res.canceled || !res.filePaths?.length) return { ok: false, canceled: true };
    const srcPath = res.filePaths[0];
    const buf = fs.readFileSync(srcPath);
    const name = path.basename(srcPath);
    fs.writeFileSync(vrmFilePath(), buf);
    fs.writeFileSync(vrmMetaPath(), JSON.stringify({ name, savedAt: new Date().toISOString() }, null, 2));
    return { ok: true, name, bytes: new Uint8Array(buf) };
  });
  ipcMain.handle("holi:save-vrm", async (_ev, payload) => {
    const name = path.basename(String(payload?.name || "avatar.vrm"));
    const buf = payload?.bytes instanceof Uint8Array ? Buffer.from(payload.bytes) : Buffer.from(payload?.bytes || []);
    fs.writeFileSync(vrmFilePath(), buf);
    fs.writeFileSync(vrmMetaPath(), JSON.stringify({ name, savedAt: new Date().toISOString() }, null, 2));
    return { ok: true, name };
  });
  ipcMain.handle("holi:load-vrm", async () => {
    const fp = vrmFilePath();
    if (!fs.existsSync(fp)) return { ok: false };
    const meta = fs.existsSync(vrmMetaPath()) ? JSON.parse(fs.readFileSync(vrmMetaPath(), "utf8")) : {};
    return { ok: true, name: String(meta?.name || "holi-avatar.vrm"), bytes: new Uint8Array(fs.readFileSync(fp)) };
  });
  ipcMain.handle("holi:clear-vrm", async () => {
    if (fs.existsSync(vrmFilePath())) fs.unlinkSync(vrmFilePath());
    if (fs.existsSync(vrmMetaPath())) fs.unlinkSync(vrmMetaPath());
    return { ok: true };
  });

  ipcMain.handle("holi:sys-stats", async () => ({ uptime: Math.round(process.uptime()), platform: process.platform }));

  // Forward ALL overlay actions cleanly
  ipcMain.on("holi:overlay-action", (_ev, action) => {
    if (action === "open-main") {
      showMainWindow(true);
      mainWindow?.webContents.send("holi:overlay-action", action);
    } else if (action === "open-settings") {
      showMainWindow(false);
      mainWindow?.webContents.send("holi:overlay-action", action);
    } else if (action === "hide-overlay") {
      overlayWindow?.hide();
      mainWindow?.webContents.send("holi:overlay-action", action);
    } else if (action === "toggle-browser") {
      const bw = ensureOverlayBrowserWindow(false);
      if (bw.isVisible()) bw.hide();
      else bw.show();
    } else if (action === "toggle-gaze-auto") {
      gazeMode = gazeMode === "auto" ? "off" : "auto";
      startOrUpdateGazeWatcher();
    } else if (action === "toggle-gaze-cursor") {
      gazeMode = gazeMode === "cursor" ? "off" : "cursor";
      startOrUpdateGazeWatcher();
    } else if (action === "toggle-gaze-eye") {
      gazeMode = gazeMode === "eye" ? "off" : "eye";
      startOrUpdateGazeWatcher();
    } else {
      if (action === "toggle-notes") showMainWindow(false);
      mainWindow?.webContents.send("holi:overlay-action", action);
    }
  });

  app.on("activate", () => {
    if (BrowserWindow.getAllWindows().length === 0) createWindow();
  });
});

app.on("before-quit", () => {
  isQuitting = true;
});

app.on("will-quit", () => {
  globalShortcut.unregisterAll();
  if (gazeTimer) clearInterval(gazeTimer);
  if (overlayBrowserWindow && !overlayBrowserWindow.isDestroyed()) overlayBrowserWindow.destroy();
  if (overlayWindow && !overlayWindow.isDestroyed()) overlayWindow.destroy();
  if (backendProcess) {
    try { backendProcess.kill(); } catch {}
    backendProcess = null;
  }
});

app.on("window-all-closed", () => {
  if (process.platform !== "darwin" && !keepOverlayAliveOnClose) app.quit();
});
