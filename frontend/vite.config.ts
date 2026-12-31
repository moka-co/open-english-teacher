import tailwindcss from "@tailwindcss/vite";
import react from "@vitejs/plugin-react";
import { defineConfig } from "vitest/config";

export default defineConfig(({ mode }) => ({
  plugins: [react(), tailwindcss()],
  server: {
    // Tests may also read the shared speech fixtures; the dev server may not.
    fs: mode === "test" ? { allow: [".", "../tests/fixtures"] } : {},
    proxy: {
      "/health": "http://127.0.0.1:8000",
      "/api": "http://127.0.0.1:8000",
    },
  },
  test: {
    environment: "jsdom",
    globals: true,
    // The theme test reads the real colours; Vitest empties CSS files by default.
    css: { include: [/src\/index\.css/] },
    setupFiles: "./src/test/setup.ts",
  },
}));
