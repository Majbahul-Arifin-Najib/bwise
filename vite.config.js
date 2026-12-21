import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'
import tailwindcss from '@tailwindcss/vite'

// The Flask server. Sharing one origin through the proxy keeps the login cookie simple.
const proxy = { '/api': process.env.API_URL ?? 'http://127.0.0.1:5000' }

export default defineConfig({
  plugins: [react(), tailwindcss()],
  server: { proxy },
  preview: { proxy },
})
