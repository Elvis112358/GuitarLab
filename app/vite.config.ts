import { svelte } from "@sveltejs/vite-plugin-svelte";
import { defineConfig } from "vitest/config";

// Razvoj: `npm run dev` (Vite na 5173) uz `python -m desktop --no-browser` (47800).
// Server prima samo svoju stranicu, pa proxy šalje Host 127.0.0.1:47800 i skida Origin.
export default defineConfig({
  plugins: [svelte()],
  server: {
    port: 5173,
    proxy: {
      "/api": {
        target: "http://127.0.0.1:47800",
        changeOrigin: true,
        configure: (proxy) => proxy.on("proxyReq", (req) => req.removeHeader("origin")),
      },
    },
  },
  build: { outDir: "dist", emptyOutDir: true },
  test: { environment: "node", include: ["src/**/*.test.ts"] },
});
