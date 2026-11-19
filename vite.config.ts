import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'
import tailwindcss from '@tailwindcss/vite'
import path from 'path'

// 看板：开发服务直接从工程根目录提供 data/ 和 .temp/ 下的结果、录音和视频，不复制物料
export default defineConfig({
  plugins: [react(), tailwindcss()],
  resolve: {
    alias: { '@': path.resolve(import.meta.dirname, './showcase') },
  },
  build: { outDir: 'dist/showcase' },
  server: {
    port: 5185,
    host: '127.0.0.1',
    strictPort: true,
    // 只有 showcase/ 是前端代码，根目录下其他目录都是实验产物和环境，不用监听；要锚在根目录，否则会把 showcase/data/ 也忽略掉
    watch: { ignored: ['data', '.temp', 'external', '.venv', 'dist', 'src', 'scripts'].map(name => path.resolve(import.meta.dirname, name, '**')) },
  },
})
