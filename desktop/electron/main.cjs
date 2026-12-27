const { app, BrowserWindow, globalShortcut, ipcMain, session } = require("electron");
const path = require("node:path");
const { spawn } = require("node:child_process");
const fs = require("node:fs");

let mainWindow = null;
let backendProcess = null;
const BACKEND_PORT = process.env.HOLI_PORT || "8765";
const BACKEND_URL = `http://127.0.0.1:${BACKEND_PORT}`;

function startBackendIfBundled() {
  // In packaged Windows x64 builds, spawn bundled PyInstaller holi-backend.exe
  const bundledExe = path.join(process.resourcesPath, "backend", "holi-backend.exe");
  if (app.isPackaged && fs.existsSync(bundledExe)) {
    backendProcess = spawn(bundledExe, [], {
      env: { ...process.env, HOLI_HOST: "127.0.0.1", HOLI_PORT: BACKEND_PORT },
      windowsHide: true,
      stdio: "ignore",
    });
  }
}

async function waitForBackend(timeoutMs = 10000) {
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
    width: 1440,
    height: 900,
    minWidth: 1080,
    minHeight: 700,
    backgroundColor: "#0B0D14",
    title: "Holi (होली) — Computer-Use Agent OS",
    autoHideMenuBar: true,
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
  session.defaultSession.setPermissionRequestHandler((_webContents, permission, callback) => {
    if (permission === "media" || permission === "audioCapture" || permission === "clipboard-read") {
      callback(true);
      return;
    }
    callback(false);
  });

  startBackendIfBundled();
  if (app.isPackaged) {
    await waitForBackend(12000);
  }
  createWindow();

  // Global emergency kill-switch hotkey for Windows x64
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
