import { defineConfig } from "@playwright/test";
import fs from "node:fs";
import os from "node:os";
import path from "node:path";

// E2E against the REAL (keyless) backend through the production frontend build.
// Prereq: `npm run build`. Servers are started here (fresh temp DB) unless already running on 8030/3200.
// Run: npm run test:e2e:real
function cachedChrome(): string | undefined {
  const root = path.join(os.homedir(), ".cache/ms-playwright");
  try {
    const d = fs.readdirSync(root).filter((x) => /^chromium-\d+$/.test(x)).sort().pop();
    const p = d && path.join(root, d, "chrome-linux64/chrome");
    return p && fs.existsSync(p) ? p : undefined;
  } catch { return undefined; }
}
// Keyless: strip every provider credential from the backend's environment.
const keyless = Object.fromEntries(Object.entries(process.env).filter(([k, v]) =>
  v !== undefined && !["ANTHROPIC_API_KEY", "CLAUDE_CODE_OAUTH_TOKEN", "ELEVENLABS_API_KEY"].includes(k))) as Record<string, string>;
const dbDir = fs.mkdtempSync(path.join(os.tmpdir(), "sarthi-e2e-"));
export default defineConfig({
  testDir: "./e2e",
  testMatch: /real-backend\.spec\.ts/,
  timeout: 90_000,
  workers: 1,
  reporter: "list",
  use: {
    baseURL: "http://localhost:3200",
    launchOptions: { executablePath: process.env.PW_CHROME || cachedChrome() },
  },
  webServer: [
    {
      command: "uv run uvicorn app.main:create_app --factory --port 8030",
      cwd: path.join(__dirname, "../backend"),
      env: { ...keyless, SARTHI_DB_PATH: path.join(dbDir, "e2e.db"), SARTHI_STEP_DELAY_S: "0.2", SARTHI_CORS_ORIGINS: "http://localhost:3200" },
      url: "http://localhost:8030/api/health",
      reuseExistingServer: process.env.PW_REUSE === "1", // on Windows killed servers can linger; never reuse a stale build silently
      timeout: 120_000,
    },
    {
      command: "npx next start -p 3200",
      env: { ...process.env, BACKEND_URL: "http://localhost:8030" } as Record<string, string>,
      url: "http://localhost:3200/healthz",
      reuseExistingServer: process.env.PW_REUSE === "1", // on Windows killed servers can linger; never reuse a stale build silently
      timeout: 120_000,
    },
  ],
});
