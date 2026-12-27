const { app, BrowserWindow, globalShortcut, ipcMain, session } = require("electron");
const path = require("node:path");
const { spawn } = require("node:child_process");
const fs = require("node:fs");

let mainWindow = null;
let backendProcess = null;
let isPinned = false;
const BACKEND_PORT = process.env.HOLI_PORT || "8765";
const BACKEND_URL = `http://127.0.0.1:${BACKEND_PORT}`;

const COMPACT_SIZE = { width: 440, height: 670 };
const EXPANDED_SIZE = { width: 1320, height: 840 };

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

function createWindow() {
  mainWindow = new BrowserWindow({
    width: COMPACT_SIZE.width,
    height: COMPACT_SIZE.height,
    minWidth: 380,
    minHeight: 520,
    backgroundColor: "#0B0D14",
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
  });
}

app.whenReady().then(async () => {
  // Always allow microphone, audio capture & clipboard inside Holi desktop window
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

  // Global Hotkey 1: Alt+Space -> Show / Hide compact Holi window
  globalShortcut.register("Alt+Space", () => {
    if (!mainWindow) return;
    if (mainWindow.isVisible() && mainWindow.isFocused()) {
      mainWindow.hide();
    } else {
      mainWindow.show();
      mainWindow.focus();
    }
  });

  // Global Hotkey 2: Ctrl+Shift+Space -> Toggle Live Voice ON/OFF from anywhere
  globalShortcut.register("CommandOrControl+Shift+Space", () => {
    if (!mainWindow) return;
    mainWindow.show();
    mainWindow.focus();
    mainWindow.webContents.send("holi:toggle-voice");
  });

  // Global Hotkey 3: Alt+Shift+Q -> Instant Emergency STOP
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

  app.on("activate", () => {
    if (BrowserWindow.getAllWindows().length === 0) createWindow();
  });
});

app.on("will-quit", () => {
  globalShortcut.unregisterAll();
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
