import tailwindcss from "@tailwindcss/vite";
import react from "@vitejs/plugin-react";
import { defineConfig } from "vite";

export default defineConfig({
  plugins: [react(), tailwindcss()],
  // Small fonts would become data: addresses, which the Content-Security-Policy refuses.
  build: { assetsInlineLimit: 0 },
});
