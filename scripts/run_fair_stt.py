"""顺序执行所有配置；不并发推理，逐配置独立日志与状态"""
from __future__ import annotations

import json
import os
import subprocess
import sys
import time
from pathlib import Path

import psutil

ROOT = Path("data/outputs/fair-2026-10-30")
CONFIGS = [("sherpa-onnx", "sensevoice-int8-2024-07-17", "cpu"),
           ("sensevoice", "small", "cpu"), ("paraformer", "paraformer-zh", "cpu"),
           ("fun-asr-nano", "fun-asr-nano-2512", "cpu")]
CONFIGS += [("faster-whisper", m, "cpu") for m in ["tiny", "base", "small", "medium", "large-v3", "turbo"]]
CONFIGS += [("whisper-cpp", m, d) for d in ["cpu", "metal"]
            for m in ["base", "small", "large-v3-turbo-q5_0", "large-v3-turbo", "large-v3"]]


def main():
    ROOT.mkdir(parents=True, exist_ok=True)
    state_path = ROOT / "status.json"
    states = json.loads(state_path.read_text()) if state_path.exists() else []
    (ROOT / "configurations.json").write_text(json.dumps(CONFIGS, indent=2) + "\n")
    for engine, model, device in CONFIGS:
        name = f"{engine}--{model}--{device}"
        folder = ROOT / name
        info_path = folder / "info.json"
        process_path = folder / "process.json"
        if (info_path.exists() and json.loads(info_path.read_text()).get("complete")
                and process_path.exists() and json.loads(process_path.read_text()).get("exit_code") == 0):
            print("SKIP COMPLETE", name, flush=True)
            continue
        stable = 0
        while stable < 3:
            cpu = psutil.cpu_percent(interval=2)
            load = os.getloadavg()[0]
            available = psutil.virtual_memory().available / 1024**3
            good = cpu < 75 and load < 24 and available > 8
            stable = stable + 1 if good else 0
            with (ROOT / "host-load.jsonl").open("a") as host_log:
                host_log.write(json.dumps(dict(time=time.time(), phase="admission", config=name,
                    cpu_percent=cpu, load1=load, available_gib=available, stable=stable)) + "\n")
            if not good:
                print("WAIT HOST LOAD", name, round(cpu, 1), round(load, 1), round(available, 1), flush=True)
            if stable < 3:
                time.sleep(10)
        folder.mkdir(exist_ok=True)
        command = [sys.executable, "-u", "scripts/fair_stt_worker.py", "--engine", engine,
                   "--model", model, "--device", device, "--output", str(folder)]
        start = time.time()
        print("START", name, flush=True)
        state = dict(config=name, started=start, status="running")
        states = [previous for previous in states if previous["config"] != name]
        states.append(state)
        (ROOT / "status.json").write_text(json.dumps(states, indent=2) + "\n")
        with (folder / "process.log").open("w") as log:
            proc = subprocess.Popen(command, stdout=log, stderr=subprocess.STDOUT, env=dict(os.environ,
                GGML_BACKEND_PATH="/opt/homebrew/opt/ggml/libexec"))
            monitor = psutil.Process(proc.pid)
            peak = 0
            load_samples = []
            last_sample = 0
            while proc.poll() is None:
                try:
                    peak = max(peak, monitor.memory_info().rss)
                except psutil.NoSuchProcess:
                    pass
                if time.time() - last_sample >= 5:
                    last_sample = time.time()
                    sample = dict(time=last_sample, phase="inference", config=name,
                                  cpu_percent=psutil.cpu_percent(), load1=os.getloadavg()[0],
                                  available_gib=psutil.virtual_memory().available / 1024**3)
                    load_samples.append(sample)
                    with (ROOT / "host-load.jsonl").open("a") as host_log:
                        host_log.write(json.dumps(sample) + "\n")
                if time.time() - start > 10800:
                    proc.terminate()
                    proc.wait(timeout=20)
                    break
                time.sleep(1)
        state.update(status="finished" if proc.returncode == 0 else "failed", exit_code=proc.returncode,
                     wall_seconds=time.time() - start, sampled_peak_rss_mib=peak / 1024**2)
        state["host_busy_samples"] = sum(s["cpu_percent"] >= 85 or s["load1"] >= 32 for s in load_samples)
        state["host_sample_count"] = len(load_samples)
        (folder / "process.json").write_text(json.dumps(state, indent=2) + "\n")
        (ROOT / "status.json").write_text(json.dumps(states, indent=2) + "\n")
        print("END", name, state["status"], round(state["wall_seconds"], 1), flush=True)
    subprocess.run([sys.executable, "scripts/fair_stt_report.py"], check=True)
    failed = [state["config"] for state in states if state["status"] != "finished"]
    if failed:
        raise RuntimeError("Incomplete configurations: " + ", ".join(failed))


if __name__ == "__main__":
    main()
