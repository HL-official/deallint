import { readFileSync } from "node:fs";
import { homedir } from "node:os";
import { join } from "node:path";
import react from "@vitejs/plugin-react";
import { defineConfig } from "vite";

// Word only opens sidebars served over HTTPS. `npm run certificate` creates these files.
function localCertificate() {
  const folder = join(homedir(), ".office-addin-dev-certs");
  return {
    key: readFileSync(join(folder, "localhost.key")),
    cert: readFileSync(join(folder, "localhost.crt")),
  };
}

export default defineConfig(({ command }) => ({
  plugins: [react()],
  server:
    command === "serve"
      ? {
          host: "localhost",
          port: 3000,
          strictPort: true,
          https: localCertificate(),
          // Pass checks on to the Python service, so it needs no certificate of its own.
          proxy: { "/check": "http://127.0.0.1:8000" },
        }
      : undefined,
}));
