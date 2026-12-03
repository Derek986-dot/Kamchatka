import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

// Куда проксировать /api и /data. Переопределяется переменной окружения —
// так SPA можно поднять против backend на другом порту (например, если 8080
// занят другим процессом).
const apiTarget = process.env.VITE_API_TARGET || "http://127.0.0.1:8080";

// Базовый путь для относительных ассетов. Для GitHub Pages — /<repo>/.
const base = process.env.VITE_BASE || "/";

export default defineConfig({
  base,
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
      "/api": apiTarget,
      "/data": apiTarget,
    },
  },
  build: { outDir: "dist" },
});
