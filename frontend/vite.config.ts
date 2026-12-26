import react from '@vitejs/plugin-react'
import { defineConfig } from 'vite'

// https://vite.dev/config/
export default defineConfig({
  plugins: [react()],
  server: {
    proxy: {
      // The backend's dashboard API. Set BACKEND_URL if it runs somewhere else.
      '/api': process.env.BACKEND_URL ?? 'http://127.0.0.1:8000',
    },
  },
})
