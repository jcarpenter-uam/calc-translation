import { resolve } from "path";
import { defineConfig, externalizeDepsPlugin } from "electron-vite";
import react from "@vitejs/plugin-react-swc";
import tailwindcss from "@tailwindcss/vite";

export default defineConfig({
  main: {
    plugins: [externalizeDepsPlugin()],
  },
  preload: {
    plugins: [externalizeDepsPlugin()],
  },
  renderer: {
    plugins: [react(), tailwindcss()],

    resolve: {
      dedupe: ["react", "react-dom", "react-i18next", "react-router-dom"],
      alias: {
        "@renderer": resolve("src/renderer/src"),
      },
    },
  },
});
