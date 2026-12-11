import { readFileSync } from "node:fs";
import { createRequire } from "node:module";
import { defineConfig } from "vite";
import react from "@vitejs/plugin-react-swc";
import tailwindcss from "@tailwindcss/vite";

const require = createRequire(import.meta.url);
const translationFiles = new Map(
  ["en", "es", "id", "zh"].map((language) => [
    `translations/${language}.json`,
    require.resolve(`@calc-translation/ui/translations/${language}`),
  ]),
);

function translations() {
  return {
    name: "calc-translations",
    configureServer(server) {
      server.middlewares.use((request, response, next) => {
        const path = request.url?.split("?")[0].slice(1);
        const source = translationFiles.get(path);
        if (!source || !["GET", "HEAD"].includes(request.method)) return next();
        response.setHeader("Content-Type", "application/json; charset=utf-8");
        response.end(request.method === "HEAD" ? undefined : readFileSync(source));
      });
    },
    generateBundle() {
      for (const [fileName, source] of translationFiles) {
        this.emitFile({ type: "asset", fileName, source: readFileSync(source) });
      }
    },
  };
}

export default defineConfig({
  resolve: { dedupe: ["react", "react-dom", "react-i18next", "react-router-dom"] },
  server: {
    proxy: {
      "/ws": "ws://localhost:8000",
      "/api": "http://localhost:8000",
    },
  },
  plugins: [react(), tailwindcss(), translations()],
});
