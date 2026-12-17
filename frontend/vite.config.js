import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'

const API_TARGET = 'http://127.0.0.1:8000'

export default defineConfig({
  plugins: [react()],
  server: {
    port: 5173,
    proxy: {
      '/api': API_TARGET,
      '/predict-risk': API_TARGET,
      '/detect-crash': API_TARGET,
      '/dispatch': API_TARGET,
      '/route': API_TARGET,
      '/scenarios': API_TARGET,
      '/hospitals': API_TARGET,
      '/health': API_TARGET,
    },
  },
})
