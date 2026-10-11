import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";
import tailwindcss from "@tailwindcss/vite";
export default defineConfig({
  // Keep workspace paths intact on Windows restricted filesystems.
  resolve: { preserveSymlinks: true },
  plugins: [react(), tailwindcss()],
  server: {
    host: "127.0.0.1",
    proxy: {
      "/api": {
        target: process.env.API_PROXY || "http://127.0.0.1:8000",
        changeOrigin: true,
      },
    },
  },
});
