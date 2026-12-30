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
    // Keep 60px clearance above Windows taskbar notification area (LOG-0010)
    y: Math.max(wa.y, wa.y + wa.height - initH - 60),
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

  // Dynamic click-through on transparent margins so overlay never blocks desktop clicks
  ipcMain.on("holi:set-ignore-mouse", (_ev, ignore) => {
    if (!overlayWindow || overlayWindow.isDestroyed()) return;
    try {
      overlayWindow.setIgnoreMouseEvents(Boolean(ignore), { forward: true });
    } catch {}
  });

  // Multi-monitor safe drag clamping (LOG-0007)
  ipcMain.on("holi:move-overlay", (_ev, pos) => {
    if (!overlayWindow || overlayWindow.isDestroyed() || !pos) return;
    stopAutoPosAnim();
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

  // Contextual smooth auto-repositioning during chatting & voice interactions (LOG-0048)
  ipcMain.on("holi:auto-position-overlay", (_ev, stateKey) => {
    if (!overlayWindow || overlayWindow.isDestroyed()) return;
    const bounds = overlayWindow.getBounds();
    const display = screen.getDisplayMatching(bounds) || screen.getPrimaryDisplay();
    const wa = display.workArea;
    // Skip auto-move in full-desktop mode
    if (bounds.width >= wa.width - 20 && bounds.height >= wa.height - 20) return;

    const sk = String(stateKey || "idle").toLowerCase();
    let tx = wa.x + wa.width - bounds.width - 18;
    let ty = wa.y + wa.height - bounds.height - 60; // default idle corner (taskbar clearance)

    if (sk === "input" || sk === "listening") {
      // Gently rise toward mid-right conversational eye level while user speaks
      tx = wa.x + wa.width - bounds.width - 28;
      ty = wa.y + Math.round((wa.height - bounds.height) * 0.56);
    } else if (sk === "speaking" || sk === "acting") {
      // Slightly closer inward during active live voice reply
      tx = wa.x + wa.width - bounds.width - 44;
      ty = wa.y + Math.round((wa.height - bounds.height) * 0.46);
    } else if (sk === "processing" || sk === "analysis" || sk === "thinking" || sk === "vision") {
      // Elevated scanning perch so center/bottom workspace remains unobstructed
      tx = wa.x + wa.width - bounds.width - 24;
      ty = wa.y + Math.max(24, Math.round((wa.height - bounds.height) * 0.22));
    } else if (sk === "error" || sk === "warning") {
      // High-visibility lower-mid alert spot without blocking center dialog
      tx = wa.x + wa.width - bounds.width - 28;
      ty = wa.y + Math.round((wa.height - bounds.height) * 0.68);
    }

    tx = Math.max(wa.x + 8, Math.min(wa.x + wa.width - bounds.width - 8, tx));
    ty = Math.max(wa.y + 8, Math.min(wa.y + wa.height - bounds.height - 60, ty));
    animateOverlayTo(tx, ty, 400);
  });

  // Move floating overlay to next monitor cleanly (LOG-0007)
  ipcMain.on("holi:move-overlay-monitor", () => {
    if (!overlayWindow || overlayWindow.isDestroyed()) return;
    stopAutoPosAnim();
    const displays = screen.getAllDisplays();
    if (displays.length < 2) return;
    const cur = screen.getDisplayMatching(overlayWindow.getBounds());
    const idx = Math.max(0, displays.findIndex((d) => d.id === cur.id));
    const next = displays[(idx + 1) % displays.length];
    const bounds = overlayWindow.getBounds();
    const nx = Math.max(next.workArea.x, next.workArea.x + next.workArea.width - bounds.width - 18);
    const ny = Math.max(next.workArea.y, next.workArea.y + next.workArea.height - bounds.height - 60);
    overlayWindow.setPosition(nx, ny);
  });

  ipcMain.handle("holi:sys-stats", () => {
    const os = require("node:os");
    const total = os.totalmem() || 1;
    const free = os.freemem() || 0;
    const ramPct = Math.round(((total - free) / total) * 100);
    const load = os.loadavg ? os.loadavg()[0] : 0;
    const cpus = Math.max(1, os.cpus()?.length || 1);
    const cpuPct = Math.max(1, Math.min(99, Math.round((load / cpus) * 100) || Math.round(ramPct * 0.12)));
    return { cpu: cpuPct, ram: ramPct };
  });

  // Voice & UI-driven overlay control (move to custom position/coords, resize %, mode, auto-pos, show/hide)
  ipcMain.on("holi:overlay-control", (_ev, cmd) => {
    if (!cmd || typeof cmd !== "object") return;
    const action = String(cmd.action || "").toLowerCase();
    if (action === "show") {
      createOverlayWindow();
      return;
    }
    if (action === "hide") {
      if (overlayWindow && !overlayWindow.isDestroyed()) {
        overlayWindow.close();
        overlayWindow = null;
      }
      return;
    }
    if (!overlayWindow || overlayWindow.isDestroyed()) {
      if (action === "move" || action === "resize" || action === "set_mode") {
        createOverlayWindow();
      } else {
        return;
      }
    }
    if (!overlayWindow || overlayWindow.isDestroyed()) return;

    if (action === "move") {
      const bounds = overlayWindow.getBounds();
      const displays = screen.getAllDisplays();
      const curDisp = screen.getDisplayMatching(bounds) || screen.getPrimaryDisplay();
      const wa = curDisp.workArea;
      const pos = String(cmd.position || "").toLowerCase();

      if (pos === "next_monitor" && displays.length > 1) {
        stopAutoPosAnim();
        const idx = Math.max(0, displays.findIndex((d) => d.id === curDisp.id));
        const next = displays[(idx + 1) % displays.length];
        const nx = Math.max(next.workArea.x, next.workArea.x + next.workArea.width - bounds.width - 18);
        const ny = Math.max(next.workArea.y, next.workArea.y + next.workArea.height - bounds.height - 60);
        animateOverlayTo(nx, ny, 380);
      } else if (typeof cmd.x === "number" && typeof cmd.y === "number" && Number.isFinite(cmd.x) && Number.isFinite(cmd.y)) {
        const tx = Math.max(wa.x + 4, Math.min(wa.x + wa.width - bounds.width - 4, Math.round(cmd.x)));
        const ty = Math.max(wa.y + 4, Math.min(wa.y + wa.height - bounds.height - 4, Math.round(cmd.y)));
        animateOverlayTo(tx, ty, 380);
      } else if (pos) {
        let tx = wa.x + wa.width - bounds.width - 18;
        let ty = wa.y + wa.height - bounds.height - 60;
        const mCoord = pos.match(/^(-?\d+)\s*[,x]\s*(-?\d+)$/);
        if (mCoord) {
          tx = Number(mCoord[1]);
          ty = Number(mCoord[2]);
        } else if (pos === "top_left") { tx = wa.x + 18; ty = wa.y + 18; }
        else if (pos === "top_right") { tx = wa.x + wa.width - bounds.width - 18; ty = wa.y + 18; }
        else if (pos === "bottom_left") { tx = wa.x + 18; ty = wa.y + wa.height - bounds.height - 60; }
        else if (pos === "bottom_right") { tx = wa.x + wa.width - bounds.width - 18; ty = wa.y + wa.height - bounds.height - 60; }
        else if (pos === "center") { tx = wa.x + Math.round((wa.width - bounds.width) / 2); ty = wa.y + Math.round((wa.height - bounds.height) / 2); }
        else if (pos === "left") { tx = wa.x + 18; ty = wa.y + Math.round((wa.height - bounds.height) / 2); }
        else if (pos === "right") { tx = wa.x + wa.width - bounds.width - 18; ty = wa.y + Math.round((wa.height - bounds.height) / 2); }
        else if (pos === "top") { tx = wa.x + Math.round((wa.width - bounds.width) / 2); ty = wa.y + 18; }
        else if (pos === "bottom") { tx = wa.x + Math.round((wa.width - bounds.width) / 2); ty = wa.y + wa.height - bounds.height - 60; }
        tx = Math.max(wa.x + 4, Math.min(wa.x + wa.width - bounds.width - 4, tx));
        ty = Math.max(wa.y + 4, Math.min(wa.y + wa.height - bounds.height - 4, ty));
        animateOverlayTo(tx, ty, 380);
      }
    }
    // Always forward command so overlay renderer pauses auto-pos on move, updates scale %, mode, or caption lang
    overlayWindow.webContents.send("holi:overlay-control", cmd);
  });

  ipcMain.on("holi:resize-overlay", (_ev, sizeArg) => {
    if (!overlayWindow || overlayWindow.isDestroyed()) return;
    const bounds = overlayWindow.getBounds();
    const display = screen.getDisplayMatching(bounds) || screen.getPrimaryDisplay();
    const wa = display.workArea;

    const cfg = typeof sizeArg === "string" ? { sizeMode: sizeArg } : (sizeArg || {});
    const sizeMode = cfg.sizeMode || "md";
    if (sizeMode === "full") {
      stopAutoPosAnim();
      overlayWindow.setBounds({ x: wa.x, y: wa.y, width: wa.width, height: wa.height }, false);
      return;
    }

    const scalePct = Math.max(50, Math.min(220, Number(cfg.scalePct) || (
      sizeMode === "sm" ? 70 : sizeMode === "lg" ? 135 : 100
    )));
    const orbitPx = Math.round(196 * (scalePct / 100));
    const dockOpen = Boolean(cfg.dockOpen);
    const studioOpen = Boolean(cfg.studioOpen);
    const captionOpen = Boolean(cfg.captionOpen);

    // Tight footprint hugging the borderless holographic orbit / companion (no wasted empty margin!)
    const padX = 24;
    const padY = 24;
    const extraW = studioOpen ? Math.max(0, 290 - (orbitPx + padX)) : (dockOpen ? Math.max(0, 266 - (orbitPx + padX)) : 0);
    const extraH = (studioOpen ? 310 : dockOpen ? 82 : 0) + (captionOpen ? 72 : 0);
    const w = Math.min(wa.width - 16, orbitPx + padX + extraW);
    const h = Math.min(wa.height - 68, orbitPx + padY + extraH);

    // Keep current center-right anchor stable without jumping off-screen
    const nx = Math.max(wa.x + 8, Math.min(wa.x + wa.width - w - 12, bounds.x + bounds.width - w));
    const ny = Math.max(wa.y + 8, Math.min(wa.y + wa.height - h - 60, bounds.y + bounds.height - h));
    overlayWindow.setBounds({ x: Math.round(nx), y: Math.round(ny), width: Math.round(w), height: Math.round(h) }, false);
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
