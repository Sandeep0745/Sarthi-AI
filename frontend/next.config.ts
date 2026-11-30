import type { NextConfig } from "next";

const nextConfig: NextConfig = {
  output: "standalone",
  distDir: process.env.NEXT_DIST_DIR || ".next", // mock/dev servers use a separate dir so they never clobber a production build
  poweredByHeader: false,
  // /api/* is proxied at runtime by src/app/api/[...path]/route.ts (BACKEND_URL read at request time).
};
export default nextConfig;
