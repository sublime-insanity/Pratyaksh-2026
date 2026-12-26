import { mkdtempSync } from 'node:fs'
import { tmpdir } from 'node:os'
import { join } from 'node:path'
import { defineConfig } from '@playwright/test'

const PORT = 8123

// Runs the real server with the built app, in the Chrome already on this computer.
export default defineConfig({
  testDir: 'layout-tests',
  fullyParallel: true,
  workers: 4,
  reporter: 'line',
  use: { baseURL: `http://127.0.0.1:${PORT}`, channel: 'chrome' },
  webServer: [
    {
      command: `.venv/bin/python -m uvicorn server.app:app --port ${PORT}`,
      cwd: '..',
      env: { PRATYAKSH_DATA: process.env.PRATYAKSH_TEST_DATA ??= mkdtempSync(join(tmpdir(), 'pratyaksh-test-')), PRATYAKSH_CODE: 'layout-test' },
      url: `http://127.0.0.1:${PORT}/api/health`,
    },
    {
      command: `.venv/bin/python -m eval.demo && .venv/bin/python -m uvicorn server.app:app --port ${PORT + 1}`,
      cwd: '..',
      env: {
        PRATYAKSH_DATA: process.env.PRATYAKSH_DEMO_DATA ??= mkdtempSync(join(tmpdir(), 'pratyaksh-demo-test-')),
        PRATYAKSH_DEMO_CLOCK: '21:30',
        PRATYAKSH_CODE: 'layout-test',
      },
      url: `http://127.0.0.1:${PORT + 1}/api/health`,
    },
  ],
})
