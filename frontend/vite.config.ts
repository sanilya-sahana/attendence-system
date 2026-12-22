import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

// One origin in development: Vite serves the app and forwards the server's paths to FastAPI.
// changeOrigin stays off so the browser's Origin header reaches the server's CSRF check unchanged.
const backend = { target: "http://127.0.0.1:8000", changeOrigin: false };

export default defineConfig({
  plugins: [react()],
  server: {
    port: 5173,
    strictPort: true,
    allowedHosts: true, // the HTTPS tunnel used for phone testing has its own host name
    proxy: { "/api": backend, "/auth": backend, "^/s/.*": backend },
  },
});
