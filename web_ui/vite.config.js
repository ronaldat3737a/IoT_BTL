import { defineConfig, loadEnv } from 'vite'
import react from '@vitejs/plugin-react'
import tailwindcss from '@tailwindcss/vite'

export default defineConfig(({ mode }) => {
  // Vite chuyển tiếp /api và /ws tới backend FastAPI,
  // nên trình duyệt chỉ nói chuyện với 1 origin (không cần cấu hình CORS khi phát triển).
  const env = loadEnv(mode, process.cwd())
  const apiTarget = env.VITE_DEV_API_TARGET || 'http://127.0.0.1:8000'

  return {
    plugins: [react(), tailwindcss()],
    server: {
      proxy: {
        '/api': apiTarget,
        '/ws': { target: apiTarget, ws: true },
      },
    },
  }
})
