import { resolve } from "node:path";
import { defineConfig } from "vite";

export default defineConfig({
  base: "./",
  build: {
    outDir: resolve(__dirname, "../services/three-renderer/dist"),
    emptyOutDir: true,
    rollupOptions: {
      input: {
        render3d: resolve(__dirname, "render3d.html"),
      },
    },
  },
});
