"""录音与三模型横向对比"""
from __future__ import annotations

import atexit
import json
import os
import select
import signal
import subprocess
import sys
import time
import uuid
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
OUTPUT = ROOT / "data/outputs/stt-ui"
os.environ.setdefault("GRADIO_ANALYTICS_ENABLED", "False")
os.environ.setdefault("GRADIO_TEMP_DIR", str(ROOT / ".temp/playground/stt-ui/cache"))
import gradio as gr
from opencc import OpenCC

converter = OpenCC("t2s")


class Models:
    def __init__(self):
        self.workers = {}

    def close(self):
        for process, log in self.workers.values():
            process.terminate()
            try:
                process.wait(timeout=5)
            except subprocess.TimeoutExpired:
                process.kill()
                process.wait()
            log.close()
        self.workers.clear()

    def call(self, name, request):
        if name not in self.workers:
            python = ROOT / (".temp/playground/mlx-stt/.venv/bin/python" if name == "qwen" else ".venv/bin/python")
            logs = ROOT / ".temp/logs"
            logs.mkdir(parents=True, exist_ok=True)
            log = (logs / f"stt-ui-{name}.log").open("a")
            process = subprocess.Popen([str(python), "-u", "-m", "ai_voice.web.worker", name],
                cwd=ROOT, env=dict(os.environ, PYTHONPATH=str(ROOT / "src")), stdin=subprocess.PIPE,
                stdout=subprocess.PIPE, stderr=log, text=True, bufsize=1)
            self.workers[name] = process, log
        process, log = self.workers[name]
        try:
            process.stdin.write(json.dumps(request) + "\n")
            process.stdin.flush()
            if not select.select([process.stdout], [], [], 600)[0]:
                raise TimeoutError("处理超过 10 分钟，请缩短录音后重试")
            line = process.stdout.readline()
            if not line:
                raise RuntimeError("模型进程退出，请重试；详细原因见本地日志")
            response = json.loads(line)
            if not response["ok"]:
                raise RuntimeError(response["error"])
            return response["result"]
        except Exception:
            process.kill()
            process.wait()
            log.close()
            del self.workers[name]
            raise


models = Models()
atexit.register(models.close)


def compare(audio, vocabulary=""):
    hotwords = list(dict.fromkeys(word.strip() for word in (vocabulary or "").splitlines() if word.strip()))
    if not audio:
        raise gr.Error("请先录音，或上传一份音频")
    texts = ["", "", ""]
    notes = ["", "", ""]
    simplified = ["", "", ""]
    conversion_notes = ["", "", ""]
    def view(status, download=None):
        return [status, *[item for column in zip(texts, notes, simplified, conversion_notes) for item in column], download]
    yield view("准备中…")
    folder = OUTPUT / (time.strftime("%Y%m%d-%H%M%S-") + uuid.uuid4().hex[:8])
    folder.mkdir(parents=True)
    wav = folder / "audio.wav"
    try:
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(audio), "-vn", "-ar", "16000",
                        "-ac", "1", "-c:a", "pcm_s16le", str(wav)], check=True, capture_output=True, timeout=120)
        prepared = models.call("nano", dict(action="prepare", audio=str(wav)))
    except Exception as error:
        yield view(f"音频准备失败：{error}")
        return
    report = dict(audio=str(wav), preparation=prepared, models={}, max_tokens=512, hotwords=hotwords,
                  note="同一音频、相同 VAD 区间、顺序识别；首次识别可能包含预热，非严格基准测试")
    for i, (name, label) in enumerate([( "qwen", "Qwen"), ("nano", "Nano"), ("sherpa", "sherpa")]):
        notes[i] = "识别中…"
        yield view(f"{i + 1}/3 · {label} 正在识别 · 音频 {prepared['duration']:.1f} 秒")
        try:
            result = models.call(name, dict(action="recognize", audio=str(wav), bounds=prepared["bounds"],
                                            hotwords=hotwords if name in ("qwen", "nano") else []))
            report["models"][name] = result
            texts[i] = result["text"] or "（无语音）"
            started = time.perf_counter()
            result["text_simplified"] = converter.convert(result["text"])
            result["simplification_seconds"] = time.perf_counter() - started
            result["simplification"] = "OpenCC t2s / opencc-python-reimplemented 0.1.7"
            simplified[i] = result["text_simplified"] or "（无语音）"
            conversion_notes[i] = f"简体转换 {result['simplification_seconds'] * 1000:.2f} ms"
            notes[i] = f"识别 **{result['seconds']:.2f} 秒** · 加载 {result['load_seconds']:.2f} 秒"
            if result.get("process_peak_gib"):
                notes[i] += f" · 进程峰值 {result['process_peak_gib']:.1f} GB"
        except Exception as error:
            texts[i] = "本项识别失败，可重新提交"
            notes[i] = str(error)
            report["models"][name] = dict(error=str(error))
        (folder / "result.json").write_text(json.dumps(report, ensure_ascii=False, indent=2))
        yield view(f"{i + 1}/3 · {label} 已处理")
    failed = sum("error" in x for x in report["models"].values())
    yield view(f"{'部分完成' if failed else '对比完成'} · 音频 {prepared['duration']:.1f} 秒 · "
               f"语音检测 {prepared['vad_seconds']:.2f} 秒", str(folder / "result.json"))


def build():
    with gr.Blocks(title="AI Voice · 语音对比") as app:
        gr.Markdown("# 语音对比")
        audio = gr.Audio(sources=["microphone", "upload"], type="filepath", label="录音或上传音频", buttons=["download"])
        with gr.Accordion("专有词汇（可选）", open=False):
            vocabulary = gr.Textbox(
                label="Qwen、Nano 支持 · sherpa 暂不支持",
                placeholder="每行一个词，例如：\n千问\nGradio\n飞书\n\n留空则不使用热词",
                lines=5,
            )
        with gr.Row():
            submit = gr.Button("开始对比", variant="primary")
            example = gr.Button("示例")
        status = gr.Markdown("")
        outputs = []
        with gr.Row():
            for label in ["Qwen", "Nano", "sherpa"]:
                with gr.Column(min_width=260):
                    gr.Markdown(f"### {label}")
                    outputs.extend([
                        gr.Textbox(label="原文", lines=5, interactive=False, buttons=["copy"]),
                        gr.Markdown(""),
                        gr.Textbox(label="简体", lines=5, interactive=False, buttons=["copy"]),
                        gr.Markdown(""),
                    ])
        download = gr.File(label="结果 JSON", interactive=False)
        example.click(lambda: str(ROOT / "data/input/zh-clean-001.wav"), outputs=audio, queue=False)
        submit.click(compare, inputs=[audio, vocabulary], outputs=[status, *outputs, download],
                     concurrency_limit=1, concurrency_id="models", api_name="compare")
    return app


def main():
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument("--port", type=int, default=7860)
    args = parser.parse_args()
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(0))
    build().queue(max_size=8).launch(server_name="127.0.0.1", server_port=args.port, share=False, footer_links=[], run_history=False,
                                   allowed_paths=[str(OUTPUT), str(ROOT / "data/input/zh-clean-001.wav")])


if __name__ == "__main__":
    main()
