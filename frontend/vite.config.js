import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'
import { VitePWA } from 'vite-plugin-pwa'

// Dev mode: Vite on :5173 forwards /api/* to FastAPI on :8000 (service worker is OFF in dev).
// Prod mode: `npm run build` -> frontend/dist, served by FastAPI (service worker ON).
export default defineConfig({
  plugins: [
    react(),
    VitePWA({
      registerType: 'autoUpdate',
      includeAssets: ['favicon.svg', 'apple-touch-icon.png'],
      manifest: {
        name: 'SAMANVAY · Rath Yatra Coordination',
        short_name: 'SAMANVAY',
        description: 'Coordination + accountability layer for Puri Rath Yatra',
        start_url: '/field',
        scope: '/',
        display: 'standalone',
        background_color: '#f6f4f1',
        theme_color: '#7a1f1f',
        icons: [
          { src: '/icon-192.png', sizes: '192x192', type: 'image/png' },
          { src: '/icon-512.png', sizes: '512x512', type: 'image/png' },
          { src: '/icon-maskable-512.png', sizes: '512x512', type: 'image/png', purpose: 'maskable' },
        ],
      },
      workbox: {
        // Cache the app shell so /field opens with no network.
        globPatterns: ['**/*.{js,css,html,svg,png,woff2}'],
        navigateFallback: '/index.html',
        navigateFallbackDenylist: [/^\/api\//],
        maximumFileSizeToCacheInBytes: 4 * 1024 * 1024,
      },
    }),
  ],
  build: {
    chunkSizeWarningLimit: 1000, // MapLibre alone is ~800 kB; it's lazy-loaded on /command only
  },
  server: {
    host: true, // lets a phone on the same Wi-Fi open the dev server
    proxy: {
      '/api': 'http://localhost:8000',
    },
  },
})
