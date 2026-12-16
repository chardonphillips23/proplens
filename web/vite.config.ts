/// <reference types="vitest/config" />
import tailwindcss from '@tailwindcss/vite'
import react from '@vitejs/plugin-react'
import { defineConfig } from 'vite'

export default defineConfig({
  plugins: [react(), tailwindcss()],
  // Production is served at "/". Pull-request previews live under "/previews/pr-<n>/",
  // so the deploy workflow sets VITE_BASE and every asset URL gets that prefix.
  base: process.env.VITE_BASE ?? '/',
  server: { port: 5173 },
  build: {
    // The map library alone is ~1 MB (300 KB compressed). It is lazy-loaded in its own chunk,
    // so the page renders first; raise the warning threshold to that known size.
    chunkSizeWarningLimit: 1200,
  },
  test: {
    environment: 'node',
    include: ['src/**/*.test.ts'],
  },
})
