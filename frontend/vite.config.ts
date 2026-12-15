import { defineConfig } from 'vite'

// 后端默认地址；需要指向其他端口时设置环境变量 VITE_PROXY_TARGET，
// 或在 .env.local 里设置 VITE_API_BASE_URL 直接用绝对地址。
const apiTarget = process.env.VITE_PROXY_TARGET ?? 'http://127.0.0.1:8000'

const proxy = {
  '/api': {
    target: apiTarget,
    changeOrigin: true,
  },
}

export default defineConfig({
  server: {
    host: '127.0.0.1',
    port: 5173,
    strictPort: false,
    proxy,
  },
  preview: {
    host: '127.0.0.1',
    port: 4173,
    strictPort: false,
    proxy,
  },
  build: {
    outDir: 'dist',
    assetsDir: 'assets',
    sourcemap: false,
    chunkSizeWarningLimit: 900,
  },
})
