import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

export default defineConfig({
  plugins: [react()],
  server: {
    host: "127.0.0.1",
    port: 5173,
    proxy: {
      "/api": {
        target: "http://127.0.0.1:8833",
        changeOrigin: true,
        // When the API is key-protected, the dev server adds the key itself so
        // it is never shipped in the browser bundle.
        headers: process.env.AIRIS_API_KEY ? { "X-API-Key": process.env.AIRIS_API_KEY } : {},
      },
    },
  },
});
