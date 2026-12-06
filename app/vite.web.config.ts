import { svelte } from "@sveltejs/vite-plugin-svelte";
import { fileURLToPath } from "node:url";
import { defineConfig } from "vite";

// Web aplikacija (faza 6c): isti kod kao program, drugi ulaz (web/index.html → src/web/main.ts).
//   npm run dev:web     (5174; server: VITE_SERVER_URL, zadano http://127.0.0.1:8000, WEB_ORIGIN=http://localhost:5174)
//   npm run build:web   → dist-web/ (statički fajlovi)
// Podešavanja u buildu: VITE_SERVER_URL, VITE_GOOGLE_CLIENT_ID, VITE_PROGRAM_URL.
const root = fileURLToPath(new URL(".", import.meta.url));

export default defineConfig({
  plugins: [svelte()],
  root: `${root}web`,
  envDir: root,
  publicDir: `${root}web/public`,  // statične stranice (privatnost.html) idu u dist-web kakve jesu
  resolve: { alias: { "/src": `${root}src` } },
  server: { port: 5174, strictPort: true, fs: { allow: [root] } },
  build: { outDir: `${root}dist-web`, emptyOutDir: true },
});
