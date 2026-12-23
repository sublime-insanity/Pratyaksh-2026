import { defineConfig } from '@playwright/test'

const PORT = 8123

// Runs the real server with the built app, in the Chrome already on this computer.
export default defineConfig({
  testDir: 'layout-tests',
  fullyParallel: true,
  workers: 4,
  reporter: 'line',
  use: { baseURL: `http://127.0.0.1:${PORT}`, channel: 'chrome' },
  webServer: {
    command: `.venv/bin/python -m uvicorn server.app:app --port ${PORT}`,
    cwd: '..',
    url: `http://127.0.0.1:${PORT}/api/health`,
  },
})
