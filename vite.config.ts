import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'
import tailwindcss from '@tailwindcss/vite'
import path from 'path'
import { ttsLab } from './showcase/server/tts-lab.ts'

// 看板：开发服务直接从工程根目录提供 data/ 和 .temp/ 下的结果、录音和视频，不复制物料
export default defineConfig({
  // ttsLab：语音合成页「现场试」的接口，第一次生成时拉起常驻的 Python 进程
  plugins: [react(), tailwindcss(), ttsLab()],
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
