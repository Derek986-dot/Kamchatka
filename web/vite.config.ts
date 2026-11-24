import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

export default defineConfig({
  plugins: [react()],
  optimizeDeps: {
    exclude: ["maplibre-gl"],
  },
  worker: {
    format: "es",
  },
  server: {
    // 127.0.0.1 явно: по умолчанию vite слушает localhost (::1), и
    // http://127.0.0.1:5173 из README и tests/e2e не открывался.
    host: "127.0.0.1",
    port: 5173,
    strictPort: true,
    proxy: {
      "/api": "http://127.0.0.1:8080",
      "/data": "http://127.0.0.1:8080",
    },
  },
  build: { outDir: "dist" },
});
