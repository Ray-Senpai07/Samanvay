import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'

// Dev mode: Vite on :5173 forwards /api/* to FastAPI on :8000.
// Prod mode: `npm run build` -> frontend/dist, served by FastAPI.
export default defineConfig({
  plugins: [react()],
  server: {
    host: true, // lets a phone on the same Wi-Fi open the dev server
    proxy: {
      '/api': 'http://localhost:8000',
    },
  },
})
