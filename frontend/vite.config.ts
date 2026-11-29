import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

// In dev, the FastAPI backend runs on :3000 and Vite proxies /api and /samples to it.
export default defineConfig({
  plugins: [react()],
  server: {
    port: 5173,
    proxy: {
      "/api": "http://localhost:3000",
      "/samples": "http://localhost:3000",
    },
  },
  build: { outDir: "dist", sourcemap: false },
});
