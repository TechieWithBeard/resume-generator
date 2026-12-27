const { contextBridge } = require('electron');

// Minimal sealed bridge: zero Node/fs APIs exposed to renderer
contextBridge.exposeInMainWorld('resumeArchitectDesktop', {
  isDesktop: true,
  platform: process.platform,
});
