const { app, BrowserWindow, dialog, globalShortcut, ipcMain, screen, session } = require("electron");
const path = require("node:path");
const { spawn } = require("node:child_process");
const fs = require("node:fs");

let mainWindow = null;
let overlayWindow = null;
let backendProcess = null;
let isPinned = false;
const BACKEND_PORT = process.env.HOLI_PORT || "8765";
const BACKEND_URL = `http://127.0.0.1:${BACKEND_PORT}`;

const COMPACT_SIZE = { width: 1180, height: 780 };
const EXPANDED_SIZE = { width: 1360, height: 860 };

function startBackendIfBundled() {
  const bundledExe = path.join(process.resourcesPath, "backend", "holi-backend.exe");
  if (app.isPackaged && fs.existsSync(bundledExe)) {
    backendProcess = spawn(bundledExe, [], {
      env: { ...process.env, HOLI_HOST: "127.0.0.1", HOLI_PORT: BACKEND_PORT },
      windowsHide: true,
      stdio: "ignore",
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

function createOverlayWindow() {
  if (overlayWindow && !overlayWindow.isDestroyed()) {
    overlayWindow.show();
    return overlayWindow;
  }
  const primaryDisplay = screen.getPrimaryDisplay();
  const { width, height } = primaryDisplay.workAreaSize;

  overlayWindow = new BrowserWindow({
    width: 340,
    height: 420,
    x: Math.max(0, width - 356),
    // Keep 60px clearance above Windows taskbar notification area (LOG-0010)
    y: Math.max(0, height - 480),
    transparent: true,
    frame: false,
    alwaysOnTop: true,
    resizable: false,
    skipTaskbar: true,
    hasShadow: false,
    backgroundColor: "#00000000",
    webPreferences: {
      preload: path.join(__dirname, "overlay-preload.cjs"),
      contextIsolation: true,
      nodeIntegration: false,
      backgroundThrottling: false,
    },
  });
  overlayWindow.setAlwaysOnTop(true, "screen-saver");
  overlayWindow.loadFile(path.join(__dirname, "overlay.html"));
  overlayWindow.on("closed", () => {
    overlayWindow = null;
  });
  return overlayWindow;
}

function showMainWindow(maximize = false) {
  if (!mainWindow || mainWindow.isDestroyed()) {
    createWindow();
  }
  if (mainWindow.isMinimized()) mainWindow.restore();
  mainWindow.show();
  if (maximize && !mainWindow.isMaximized()) {
    mainWindow.maximize();
  }
  mainWindow.focus();
}

function createWindow() {
  mainWindow = new BrowserWindow({
    width: COMPACT_SIZE.width,
    height: COMPACT_SIZE.height,
    minWidth: 420,
    minHeight: 560,
    backgroundColor: "#090d14",
    title: "Holi (होली)",
    autoHideMenuBar: true,
    alwaysOnTop: isPinned,
    webPreferences: {
      preload: path.join(__dirname, "preload.cjs"),
      contextIsolation: true,
      nodeIntegration: false,
    },
  });

  const devUrl = process.env.HOLI_DEV_URL;
  if (devUrl) {
    mainWindow.loadURL(devUrl);
  } else {
    const distHtml = path.join(__dirname, "..", "dist", "index.html");
    if (fs.existsSync(distHtml)) {
      mainWindow.loadFile(distHtml);
    } else {
      mainWindow.loadURL(BACKEND_URL);
    }
  }

  mainWindow.on("closed", () => {
    mainWindow = null;
    if (overlayWindow && !overlayWindow.isDestroyed()) {
      overlayWindow.close();
      overlayWindow = null;
    }
  });
}

app.whenReady().then(async () => {
  session.defaultSession.setPermissionCheckHandler((_wc, permission) => {
    return permission === "media" || permission === "audioCapture" || permission === "clipboard-read";
  });
  session.defaultSession.setPermissionRequestHandler((_wc, permission, callback) => {
    callback(
      permission === "media" ||
        permission === "audioCapture" ||
        permission === "clipboard-read" ||
        permission === "mediaKeySystem"
    );
  });

  startBackendIfBundled();
  if (app.isPackaged) {
    await waitForBackend(12000);
  }
  createWindow();
  // Auto-pop up floating Liquid Glass holographic overlay on launch
  createOverlayWindow();

  globalShortcut.register("Alt+Space", () => {
    if (!mainWindow) return;
    if (mainWindow.isVisible() && mainWindow.isFocused()) {
      mainWindow.hide();
    } else {
      showMainWindow(false);
    }
  });

  globalShortcut.register("CommandOrControl+Shift+Space", () => {
    showMainWindow(false);
    if (mainWindow) {
      mainWindow.webContents.send("holi:toggle-voice");
    }
  });

  // Global Mute Hotkey (LOG-0001)
  globalShortcut.register("CommandOrControl+Shift+M", () => {
    if (mainWindow && !mainWindow.isDestroyed()) {
      mainWindow.webContents.send("holi:toggle-mute");
    }
    if (overlayWindow && !overlayWindow.isDestroyed()) {
      overlayWindow.webContents.send("holi:toggle-mute");
    }
  });

  globalShortcut.register("Alt+Shift+Q", () => {
    fetch(`${BACKEND_URL}/api/safety/kill`, { method: "POST" }).catch(() => {});
    if (mainWindow) {
      mainWindow.webContents.send("holi:emergency-stop");
    }
  });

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
    if (enabled) {
      createOverlayWindow();
      return true;
    }
    if (overlayWindow && !overlayWindow.isDestroyed()) {
      overlayWindow.close();
      overlayWindow = null;
    }
    return false;
  });

  ipcMain.on("holi:overlay-state", (_ev, payload) => {
    if (overlayWindow && !overlayWindow.isDestroyed()) {
      overlayWindow.webContents.send("holi:overlay-state", payload);
    }
  });

  ipcMain.on("holi:overlay-lip", (_ev, payload) => {
    if (overlayWindow && !overlayWindow.isDestroyed()) {
      overlayWindow.webContents.send("holi:overlay-lip", payload);
    }
  });

  // Multi-monitor safe drag clamping (LOG-0007)
  ipcMain.on("holi:move-overlay", (_ev, pos) => {
    if (!overlayWindow || overlayWindow.isDestroyed() || !pos) return;
    if (typeof pos.x === "number" && typeof pos.y === "number" && Number.isFinite(pos.x) && Number.isFinite(pos.y)) {
      const bounds = overlayWindow.getBounds();
      const displays = screen.getAllDisplays();
      const minX = Math.min(...displays.map((d) => d.workArea.x));
      const minY = Math.min(...displays.map((d) => d.workArea.y));
      const maxX = Math.max(...displays.map((d) => d.workArea.x + d.workArea.width)) - 80;
      const maxY = Math.max(...displays.map((d) => d.workArea.y + d.workArea.height)) - 80;
      const cx = Math.max(minX - bounds.width + 80, Math.min(maxX, Math.round(pos.x)));
      const cy = Math.max(minY, Math.min(maxY, Math.round(pos.y)));
      overlayWindow.setPosition(cx, cy);
    }
  });

  // Move floating overlay to next monitor cleanly (LOG-0007)
  ipcMain.on("holi:move-overlay-monitor", () => {
    if (!overlayWindow || overlayWindow.isDestroyed()) return;
    const displays = screen.getAllDisplays();
    if (displays.length < 2) return;
    const cur = screen.getDisplayMatching(overlayWindow.getBounds());
    const idx = Math.max(0, displays.findIndex((d) => d.id === cur.id));
    const next = displays[(idx + 1) % displays.length];
    const bounds = overlayWindow.getBounds();
    const nx = Math.max(next.workArea.x, next.workArea.x + next.workArea.width - bounds.width - 16);
    const ny = Math.max(next.workArea.y, next.workArea.y + next.workArea.height - bounds.height - 60);
    overlayWindow.setPosition(nx, ny);
  });

  ipcMain.on("holi:resize-overlay", (_ev, sizeMode) => {
    if (!overlayWindow || overlayWindow.isDestroyed()) return;
    const display = screen.getDisplayMatching(overlayWindow.getBounds()) || screen.getPrimaryDisplay();
    const wa = display.workArea;
    if (sizeMode === "full") {
      overlayWindow.setBounds({ x: wa.x, y: wa.y, width: wa.width, height: wa.height }, true);
      overlayWindow.setIgnoreMouseEvents(false);
      return;
    }
    const dims =
      sizeMode === "sm"
        ? { w: 236, h: 295 }
        : sizeMode === "lg"
          ? { w: 480, h: 560 }
          : { w: 340, h: 420 };
    const nx = Math.max(wa.x, wa.x + wa.width - dims.w - 16);
    // Keep 60px clearance above taskbar notification area (LOG-0010)
    const ny = Math.max(wa.y, wa.y + wa.height - dims.h - 60);
    overlayWindow.setBounds({ x: nx, y: ny, width: dims.w, height: dims.h }, true);
  });

  // Persistent 3D VRM Avatar storage inside %APPDATA%\Holi (Windows x64)
  const vrmDir = () => app.getPath("userData");
  const vrmFilePath = () => path.join(vrmDir(), "holi-avatar.vrm");
  const vrmMetaPath = () => path.join(vrmDir(), "holi-vrm-meta.json");

  ipcMain.handle("holi:pick-vrm", async () => {
    const owner = overlayWindow && !overlayWindow.isDestroyed() ? overlayWindow : mainWindow;
    const res = await dialog.showOpenDialog(owner || undefined, {
      title: "Select 3D VRM Avatar Model (.vrm)",
      filters: [{ name: "VRM 3D Avatar", extensions: ["vrm"] }],
      properties: ["openFile"],
    });
    if (res.canceled || !res.filePaths?.length) return { ok: false, canceled: true };
    const srcPath = res.filePaths[0];
    try {
      const stat = fs.statSync(srcPath);
      if (stat.size > 80 * 1024 * 1024) {
        return { ok: false, error: "VRM file exceeds 80 MB limit." };
      }
      const buf = fs.readFileSync(srcPath);
      const name = path.basename(srcPath);
      fs.writeFileSync(vrmFilePath(), buf);
      fs.writeFileSync(vrmMetaPath(), JSON.stringify({ name, savedAt: new Date().toISOString() }, null, 2));
      return { ok: true, name, bytes: new Uint8Array(buf) };
    } catch (err) {
      return { ok: false, error: String(err?.message || err) };
    }
  });

  ipcMain.handle("holi:save-vrm", async (_ev, payload) => {
    try {
      const name = path.basename(String(payload?.name || "avatar.vrm"));
      const raw = payload?.bytes;
      const buf = raw instanceof Uint8Array ? Buffer.from(raw) : Buffer.from(raw || []);
      if (!buf.length) return { ok: false, error: "Empty VRM file." };
      if (buf.length > 80 * 1024 * 1024) return { ok: false, error: "VRM file exceeds 80 MB limit." };
      fs.writeFileSync(vrmFilePath(), buf);
      fs.writeFileSync(vrmMetaPath(), JSON.stringify({ name, savedAt: new Date().toISOString() }, null, 2));
      return { ok: true, name };
    } catch (err) {
      return { ok: false, error: String(err?.message || err) };
    }
  });

  ipcMain.handle("holi:load-vrm", async () => {
    try {
      const fp = vrmFilePath();
      if (!fs.existsSync(fp)) return { ok: false };
      let name = "holi-avatar.vrm";
      if (fs.existsSync(vrmMetaPath())) {
        try {
          const meta = JSON.parse(fs.readFileSync(vrmMetaPath(), "utf8"));
          if (meta?.name) name = String(meta.name);
        } catch {}
      }
      const buf = fs.readFileSync(fp);
      return { ok: true, name, bytes: new Uint8Array(buf) };
    } catch (err) {
      return { ok: false, error: String(err?.message || err) };
    }
  });

  ipcMain.handle("holi:clear-vrm", async () => {
    try {
      if (fs.existsSync(vrmFilePath())) fs.unlinkSync(vrmFilePath());
      if (fs.existsSync(vrmMetaPath())) fs.unlinkSync(vrmMetaPath());
      return { ok: true };
    } catch (err) {
      return { ok: false, error: String(err?.message || err) };
    }
  });

  // Two-way controls clicked directly inside the floating holographic overlay
  ipcMain.on("holi:overlay-action", (_ev, action) => {
    if (action === "open-main") {
      showMainWindow(true);
      if (mainWindow) mainWindow.webContents.send("holi:overlay-action", "open-main");
    } else if (action === "open-settings") {
      showMainWindow(false);
      if (mainWindow) mainWindow.webContents.send("holi:overlay-action", "open-settings");
    } else if (action === "hide-overlay") {
      if (overlayWindow && !overlayWindow.isDestroyed()) {
        overlayWindow.close();
        overlayWindow = null;
      }
      if (mainWindow) mainWindow.webContents.send("holi:overlay-action", "hide-overlay");
    } else if (action === "toggle-voice" || action === "toggle-captions") {
      if (mainWindow) mainWindow.webContents.send("holi:overlay-action", action);
    }
  });

  app.on("activate", () => {
    if (BrowserWindow.getAllWindows().length === 0) createWindow();
  });
});

app.on("will-quit", () => {
  globalShortcut.unregisterAll();
  if (overlayWindow && !overlayWindow.isDestroyed()) overlayWindow.close();
  if (backendProcess) {
    try {
      backendProcess.kill();
    } catch {}
    backendProcess = null;
  }
});

app.on("window-all-closed", () => {
  if (process.platform !== "darwin") app.quit();
});
