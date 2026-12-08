import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

// В dev-режиме Vite проксирует /api на локальный backend (порт 8000).
// В docker compose фронтенд раздаётся nginx, который делает то же самое.
export default defineConfig({
  plugins: [react()],
  server: {
    port: 5173,
    proxy: {
      "/api": {
        target: "http://127.0.0.1:8000",
        changeOrigin: true,
      },
    },
  },
});
