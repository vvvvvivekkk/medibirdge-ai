import react from "@vitejs/plugin-react";
import { defineConfig } from "vite";

// In development the website runs on :5173 and passes /api calls to the Python server on :8000.
export default defineConfig({
  plugins: [react()],
  server: { proxy: { "/api": "http://127.0.0.1:8000" } },
});
