import { defineConfig } from 'vite'
import vue from '@vitejs/plugin-vue'
import tailwindcss from '@tailwindcss/vite'

const api = process.env.WR_API || 'http://localhost:8790'
export default defineConfig({
  plugins: [vue(), tailwindcss()],
  server: {
    port: 5180,
    proxy: Object.fromEntries(['/api', '/icons', '/splash', '/videos'].map(p => [p, api])),
  },
})
