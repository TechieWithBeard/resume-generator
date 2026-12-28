const { app, BrowserWindow, session, shell, dialog } = require('electron');
const { spawn } = require('child_process');
const crypto = require('crypto');
const fs = require('fs');
const http = require('http');
const net = require('net');
const path = require('path');

let mainWindow = null;
let backendProcess = null;
let activePort = null;
let quitting = false;

const SESSION_APP_TOKEN = crypto.randomBytes(32).toString('hex');

function getFreeLoopbackPort() {
  return new Promise((resolve, reject) => {
    const server = net.createServer();
    server.unref();
    server.on('error', reject);
    server.listen(0, '127.0.0.1', () => {
      const address = server.address();
      const port = address && typeof address === 'object' ? address.port : 8765;
      server.close(() => resolve(port));
    });
  });
}

function resolveProjectRoot() {
  if (app.isPackaged) {
    return process.resourcesPath;
  }
  return path.resolve(__dirname, '..');
}

function resolvePythonExecutable(projectRoot) {
  if (process.env.RESUME_ARCHITECT_PYTHON && fs.existsSync(process.env.RESUME_ARCHITECT_PYTHON)) {
    return process.env.RESUME_ARCHITECT_PYTHON;
  }
  const candidates = [
    path.resolve(projectRoot, '.venv', 'bin', 'python'),
    path.resolve(projectRoot, '..', '.venv', 'bin', 'python'),
    path.resolve(projectRoot, '..', '..', '.venv', 'bin', 'python'),
    path.resolve(projectRoot, '.venv', 'Scripts', 'python.exe'),
    path.resolve(projectRoot, '..', '.venv', 'Scripts', 'python.exe'),
  ];
  for (const candidate of candidates) {
    if (fs.existsSync(candidate)) {
      return candidate;
    }
  }
  return process.platform === 'win32' ? 'python' : 'python3';
}

function startBackendSidecar(port) {
  const projectRoot = resolveProjectRoot();
  const bundledBinary = path.join(
    projectRoot,
    'backend-bin',
    process.platform === 'win32' ? 'resume-architect-engine.exe' : 'resume-architect-engine'
  );

  const childEnv = {
    ...process.env,
    HOST: '127.0.0.1',
    PORT: String(port),
    ENV: 'production',
    PYTHONUNBUFFERED: '1',
    RESUME_ARCHITECT_RESOURCES_DIR: projectRoot,
    RESUME_ARCHITECT_DATA_DIR: app.getPath('userData'),
    RESUME_ARCHITECT_APP_TOKEN: SESSION_APP_TOKEN,
  };

  if (app.isPackaged && fs.existsSync(bundledBinary)) {
    backendProcess = spawn(bundledBinary, [], {
      cwd: projectRoot,
      env: childEnv,
      stdio: ['ignore', 'pipe', 'pipe'],
    });
  } else {
    const pythonBin = resolvePythonExecutable(projectRoot);
    backendProcess = spawn(pythonBin, [path.join(projectRoot, 'backend', 'run.py')], {
      cwd: projectRoot,
      env: childEnv,
      stdio: ['ignore', 'pipe', 'pipe'],
    });
  }

  backendProcess.stdout.on('data', (chunk) => {
    process.stdout.write(`[backend] ${chunk}`);
  });
  backendProcess.stderr.on('data', (chunk) => {
    process.stderr.write(`[backend:err] ${chunk}`);
  });
  backendProcess.on('exit', (code) => {
    if (!quitting && code !== 0) {
      dialog.showErrorBox(
        'Resume Architect Engine Stopped',
        `Local engine exited unexpectedly (code ${code}). Check Python/Ollama setup.`
      );
    }
  });
}

function waitForBackendReady(port, timeoutMs = 20000) {
  const deadline = Date.now() + timeoutMs;
  return new Promise((resolve, reject) => {
    const probe = () => {
      if (Date.now() > deadline) {
        reject(new Error('Timed out waiting for local Resume Architect engine to start.'));
        return;
      }
      const req = http.get(`http://127.0.0.1:${port}/api/health`, (res) => {
        res.resume();
        if (res.statusCode === 200) {
          resolve();
        } else {
          setTimeout(probe, 250);
        }
      });
      req.on('error', () => setTimeout(probe, 250));
      req.setTimeout(1500, () => {
        req.destroy();
        setTimeout(probe, 250);
      });
    };
    probe();
  });
}

function installDesktopSecurityPolicies(port) {
  const localOrigin = `http://127.0.0.1:${port}`;
  const defaultSession = session.defaultSession;

  // Deny invasive OS permissions by default (camera, mic, geolocation, notifications)
  defaultSession.setPermissionRequestHandler((_webContents, permission, callback) => {
    const allowed = new Set(['clipboard-sanitized-write']);
    callback(allowed.has(permission));
  });

  // Inject per-launch CSPRNG X-App-Token at privileged network layer ONLY for our local backend
  defaultSession.webRequest.onBeforeSendHeaders(
    { urls: [`${localOrigin}/api/*`] },
    (details, callback) => {
      const requestHeaders = {
        ...details.requestHeaders,
        'X-App-Token': SESSION_APP_TOKEN,
      };
      callback({ requestHeaders });
    }
  );
}

function createWindow(port) {
  const localUrl = `http://127.0.0.1:${port}/`;
  const appIconPath = path.join(__dirname, 'build', 'icon.png');
  const windowIcon = fs.existsSync(appIconPath) ? appIconPath : undefined;

  if (process.platform === 'darwin' && app.dock && windowIcon) {
    app.dock.setIcon(windowIcon);
  }

  mainWindow = new BrowserWindow({
    width: 1420,
    height: 920,
    minWidth: 1080,
    minHeight: 720,
    title: 'Resume Architect',
    icon: windowIcon,
    backgroundColor: '#f8fafc',
    webPreferences: {
      preload: path.join(__dirname, 'preload.js'),
      contextIsolation: true,
      nodeIntegration: false,
      sandbox: true,
      webSecurity: true,
      allowRunningInsecureContent: false,
      devTools: !app.isPackaged,
    },
  });

  // Prevent navigation outside the local app; open trusted HTTPS external links in system browser
  mainWindow.webContents.setWindowOpenHandler(({ url }) => {
    if (url.startsWith('https://')) {
      shell.openExternal(url);
    }
    return { action: 'deny' };
  });

  mainWindow.webContents.on('will-navigate', (event, targetUrl) => {
    if (!targetUrl.startsWith(localUrl)) {
      event.preventDefault();
      if (targetUrl.startsWith('https://')) {
        shell.openExternal(targetUrl);
      }
    }
  });

  mainWindow.loadURL(localUrl);
}

function stopBackend() {
  if (!backendProcess || backendProcess.killed) return;
  try {
    backendProcess.kill('SIGTERM');
    setTimeout(() => {
      if (backendProcess && !backendProcess.killed) {
        backendProcess.kill('SIGKILL');
      }
    }, 2000);
  } catch (_) {
    // ignore cleanup race
  }
}

app.whenReady().then(async () => {
  try {
    activePort = await getFreeLoopbackPort();
    installDesktopSecurityPolicies(activePort);
    startBackendSidecar(activePort);
    await waitForBackendReady(activePort);
    createWindow(activePort);
  } catch (err) {
    dialog.showErrorBox('Desktop Startup Failed', err.message || String(err));
    stopBackend();
    app.quit();
  }
});

app.on('before-quit', () => {
  quitting = true;
  stopBackend();
});

app.on('window-all-closed', () => {
  quitting = true;
  stopBackend();
  app.quit();
});
