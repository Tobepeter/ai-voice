import { spawn, spawnSync, type ChildProcess } from 'node:child_process'
import { existsSync, mkdirSync, writeFileSync } from 'node:fs'
import type { IncomingMessage, ServerResponse } from 'node:http'
import path from 'node:path'
import { createInterface } from 'node:readline'
import type { Plugin } from 'vite'
import { labModels, refPresets } from '../data/tts-lab.ts'

// 看板「现场试」的后端：Vite 开发服务里挂几个接口，第一次生成时拉起常驻的 Python 进程（scripts/research/tts/lab_worker.py），
// 它闲置 10 分钟自己退出、下次生成再拉起；pnpm dev 退出时也一起退出，不用另外启动服务。生成的语音和录的参考都写到 data/outputs/tts-lab/（不进 Git）
//   GET  /api/tts/status      进程和模型状态
//   POST /api/tts/generate    {model, ref: 预设 key 或录音路径, refText, text} → 生成的语音地址和耗时
//   POST /api/tts/upload      请求体是录音或上传的音频 → 转成 wav，用本机 stt 转写出文字稿
const ROOT = path.resolve(import.meta.dirname, '../..')
const PYTHON = path.join(ROOT, '.temp/playground/mlx-stt/.venv/bin/python')
const WORKER = path.join(ROOT, 'scripts/research/tts/lab_worker.py')
const OUT = 'data/outputs/tts-lab'

type Pending = { resolve: (value: any) => void; reject: (error: Error) => void }

export function ttsLab(): Plugin {
  let worker: ChildProcess | undefined
  let seq = 0
  const pending = new Map<number, Pending>()
  let stderr: string[] = []

  const start = () => {
    if (worker) return worker
    worker = spawn(PYTHON, [WORKER], { cwd: ROOT, env: { ...process.env, HF_HUB_OFFLINE: '1' }, stdio: ['pipe', 'pipe', 'pipe'] })
    createInterface({ input: worker.stdout! }).on('line', line => {
      const message = JSON.parse(line)
      pending.get(message.id)?.resolve(message)
      pending.delete(message.id)
    })
    // 只留最后几行，进程意外退出时带进报错里
    createInterface({ input: worker.stderr! }).on('line', line => {
      stderr = [...stderr.slice(-20), line]
    })
    // 闲置太久它会自己退出（正常退出，下次 call 再拉起）；只有还有请求在等时才算出错
    worker.on('exit', code => {
      worker = undefined
      for (const item of pending.values()) item.reject(new Error(`合成进程退出了（${code}）：${stderr.slice(-3).join(' ')}`))
      pending.clear()
    })
    return worker
  }

  const call = (request: object) =>
    new Promise<any>((resolve, reject) => {
      const id = ++seq
      pending.set(id, { resolve, reject })
      start().stdin!.write(JSON.stringify({ id, ...request }) + '\n')
    })

  const stop = () => worker?.kill()

  return {
    name: 'tts-lab',
    configureServer(server) {
      server.httpServer?.once('close', stop)
      process.once('exit', stop)
      server.middlewares.use('/api/tts', async (req, res) => {
        try {
          if (req.method === 'GET' && req.url === '/status') {
            const running = !!worker
            return send(res, running ? await call({ cmd: 'status' }) : { ok: true, model: null, running: false })
          }
          if (req.method === 'POST' && req.url === '/generate') return send(res, await generate(JSON.parse((await body(req)).toString())))
          if (req.method === 'POST' && req.url === '/upload') return send(res, upload(await body(req), req.headers['content-type'] ?? ''))
          send(res, { ok: false, error: '没有这个接口' }, 404)
        } catch (error) {
          send(res, { ok: false, error: String(error instanceof Error ? error.message : error) }, 500)
        }
      })
    },
  }

  async function generate(input: { model: string; ref: string; refText?: string | null; text: string }) {
    if (!labModels.some(model => model.key === input.model)) throw new Error(`不支持的模型：${input.model}`)
    if (!input.text?.trim()) throw new Error('要读的话是空的')
    const ref = resolveRef(input.ref)
    const name = `${Date.now()}-${input.model}.wav`
    const result = await call({ cmd: 'generate', model: input.model, ref, ref_text: input.refText || null, text: input.text, out: path.join(ROOT, OUT, name) })
    return result.ok ? { ...result, audio: `${OUT}/${name}` } : result
  }

  // 参考录音只认预设和自己录 / 上传的那些，不接受任意路径
  function resolveRef(ref: string) {
    const preset = refPresets.find(item => item.key === ref)
    const file = preset ? preset.path : ref
    if (!preset && !(file.startsWith(`${OUT}/refs/`) && !file.includes('..'))) throw new Error('参考录音不在预设里，也不是这里录的')
    const full = path.join(ROOT, file)
    if (!existsSync(full)) throw new Error(`参考录音不见了：${file}`)
    return full
  }

  // 浏览器录音一般是 webm / mp4，统一转成 24k 单声道 wav，再用本机 stt 转写出文字稿
  function upload(data: Buffer, type: string) {
    const folder = path.join(ROOT, OUT, 'refs')
    mkdirSync(folder, { recursive: true })
    const stamp = Date.now()
    const ext = type.includes('mp4') ? 'mp4' : type.includes('wav') ? 'wav' : type.includes('mpeg') ? 'mp3' : 'webm'
    const raw = path.join(folder, `${stamp}.${ext}`)
    const wav = path.join(folder, `${stamp}.wav`)
    writeFileSync(raw, data)
    const converted = spawnSync('ffmpeg', ['-v', 'error', '-y', '-i', raw, '-ac', '1', '-ar', '24000', wav])
    if (converted.status !== 0) throw new Error(`转 wav 失败：${converted.stderr.toString().slice(0, 200)}`)
    const probe = spawnSync('ffprobe', ['-v', 'error', '-show_entries', 'format=duration', '-of', 'csv=p=0', wav])
    const heard = spawnSync('stt', ['transcribe', wav, '--json'], { timeout: 120_000 })
    const text = heard.status === 0 ? JSON.parse(heard.stdout.toString()).text.replace(/\s*\n\s*/g, '') : ''
    return { ok: true, path: `${OUT}/refs/${stamp}.wav`, seconds: Number(probe.stdout.toString().trim()), text }
  }
}

function body(req: IncomingMessage) {
  return new Promise<Buffer>((resolve, reject) => {
    const chunks: Buffer[] = []
    req.on('data', chunk => chunks.push(chunk))
    req.on('end', () => resolve(Buffer.concat(chunks)))
    req.on('error', reject)
  })
}

function send(res: ServerResponse, data: object, status = 200) {
  res.statusCode = status
  res.setHeader('Content-Type', 'application/json; charset=utf-8')
  res.end(JSON.stringify(data))
}
