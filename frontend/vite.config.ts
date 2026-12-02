import { defineConfig } from 'vite';
import react from '@vitejs/plugin-react';

// Development server runs on http://localhost:5173 and forwards every /api
// request to the stdlib backend. Keeping the proxy here means the browser only
// ever talks to one origin, so no CORS configuration is needed.
export default defineConfig({
  plugins: [react()],
  server: {
    port: 5173,
    proxy: {
      '/api': {
        target: 'http://127.0.0.1:8000',
        changeOrigin: true,
      },
    },
  },
});
