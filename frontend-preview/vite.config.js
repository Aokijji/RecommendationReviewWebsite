import { defineConfig } from "vite";

export default defineConfig({
  server: {
    proxy: {
      // 1. Forward API calls to FastAPI through the same origin the browser opened.
      // Match /api/ so a frontend module such as /api.js still loads from Vite.
      "^/api/": {
        target: process.env.RR_API_TARGET || "http://127.0.0.1:8000",
        rewrite: (path) => path.replace(/^\/api/, ""),
      },
    },
  },
});
