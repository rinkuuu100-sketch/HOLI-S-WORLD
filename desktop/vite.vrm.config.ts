import { defineConfig } from "vite";
import path from "node:path";

export default defineConfig({
  publicDir: false,
  build: {
    outDir: path.resolve(__dirname, "electron/assets"),
    emptyOutDir: false,
    minify: "esbuild",
    sourcemap: false,
    lib: {
      entry: path.resolve(__dirname, "src/overlay/vrmEngine.ts"),
      name: "HoliVRMEngineLib",
      formats: ["iife"],
      fileName: () => "holi-vrm-engine.js",
    },
    rollupOptions: {
      output: {
        inlineDynamicImports: true,
      },
    },
  },
});
