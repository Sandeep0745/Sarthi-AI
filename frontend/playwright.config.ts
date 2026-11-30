import { defineConfig } from "@playwright/test";
import fs from "node:fs";
import os from "node:os";
import path from "node:path";

// Use the bundled browser when it matches; otherwise fall back to any cached chromium.
function cachedChrome(): string | undefined {
  const root = path.join(os.homedir(), ".cache/ms-playwright");
  try {
    const d = fs.readdirSync(root).filter((x) => /^chromium-\d+$/.test(x)).sort().pop();
    const p = d && path.join(root, d, "chrome-linux64/chrome");
    return p && fs.existsSync(p) ? p : undefined;
  } catch { return undefined; }
}
const exe = process.env.PW_CHROME || undefined;
export default defineConfig({
  testDir: "./e2e",
  testIgnore: /real-backend/,
  timeout: 45_000,
  reporter: "list",
  use: {
    baseURL: "http://localhost:3100",
    launchOptions: { executablePath: exe ?? cachedChrome() },
  },
  webServer: {
    // env via the option, not "VAR=x cmd", so this also runs from Windows shells
    command: "npx next dev -p 3100",
    env: { ...process.env, NEXT_PUBLIC_MOCK: "1", NEXT_DIST_DIR: ".next-mock" } as Record<string, string>,
    url: "http://localhost:3100/healthz",
    reuseExistingServer: process.env.PW_REUSE === "1", // on Windows killed servers can linger; never reuse a stale build silently
    timeout: 120_000,
  },
});
