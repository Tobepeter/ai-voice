#!/usr/bin/env node
import { spawnSync } from "node:child_process";
import { existsSync, rmSync } from "node:fs";
import { dirname, resolve } from "node:path";
import { fileURLToPath } from "node:url";
import { Command, Option } from "commander";

const ROOT = resolve(dirname(fileURLToPath(import.meta.url)), "..");
const PYTHON = resolve(ROOT, "external/qwen3-tts/.venv/bin/python");
const RUNNER = resolve(ROOT, "scripts/run_qwen3_tts.py");
const DEFAULT_VOICE = "data/input/voice-cloning/refs/user/tobe-voice.wav";

function timestamp() {
  const now = new Date();
  const pad = (value) => String(value).padStart(2, "0");
  return [
    now.getFullYear(),
    pad(now.getMonth() + 1),
    pad(now.getDate()),
    "-",
    pad(now.getHours()),
    pad(now.getMinutes()),
    pad(now.getSeconds()),
  ].join("");
}

function expandHome(pathText) {
  if (!pathText) return pathText;
  if (pathText === "~") return process.env.HOME;
  if (pathText.startsWith("~/")) return `${process.env.HOME}/${pathText.slice(2)}`;
  return pathText;
}

function removeSidecarJson(output) {
  const expanded = expandHome(output);
  const jsonPath = expanded.replace(/\.[^.]+$/, ".json");
  if (existsSync(jsonPath)) rmSync(jsonPath);
}

const program = new Command();

program
  .name("clone_voice_qwen")
  .description("Generate a cloned voice sample with Qwen3-TTS")
  .option("--text <text>", "text to synthesize")
  .option("--target-text <txt>", "read text to synthesize from a file")
  .addOption(new Option("--model <model>", "model size").choices(["0.6b", "1.7b"]).default("1.7b"))
  .option("--voice <audio>", "reference voice audio", DEFAULT_VOICE)
  .option("--prompt-text <txt>", "reference text; default is same-name .txt / .auto.txt / SenseVoice auto")
  .option("--output <wav>", "output wav path; default includes model and timestamp")
  .option("--keep-meta", "keep sidecar JSON metadata", false)
  .option("--device <device>", "device passed to qwen-tts", "cpu")
  .option("--dtype <dtype>", "dtype passed to qwen-tts", "float32")
  .addHelpText(
    "after",
    `
Examples:
  $ node scripts/clone_voice_qwen.js --text '你好，这是一次声音克隆测试。'
  $ node scripts/clone_voice_qwen.js --model 0.6b --text '用小模型快速试一下。'
  $ node scripts/clone_voice_qwen.js --target-text data/input/voice-cloning/texts/zh-basic.txt
  $ node scripts/clone_voice_qwen.js --voice data/input/voice-cloning/refs/user/eating-voice.wav --prompt-text data/input/voice-cloning/refs/user/eating-voice.auto.txt --text '你好，这是一次指定参考声音的测试。'
  $ node scripts/clone_voice_qwen.js --text '保留元数据。' --output ~/Downloads/qwen-test.wav --keep-meta

Notes:
  Defaults use model 1.7b, cpu, float32, and data/input/voice-cloning/refs/user/tobe-voice.wav
  Current reliable local route is cpu + float32; mps + float16 failed in the first smoke test
`,
  );

program.parse();

const options = program.opts();
if (options.text && options.targetText) {
  program.error("Use either --text or --target-text, not both");
}
if (!options.text && !options.targetText) {
  program.error("Missing --text or --target-text");
}

const output = expandHome(
  options.output ?? `~/Downloads/voice-qwen-${options.model}-${timestamp()}.wav`,
);

const args = [
  RUNNER,
  "--model",
  options.model,
  "--device",
  options.device,
  "--dtype",
  options.dtype,
  "--prompt-wav",
  options.voice,
];

if (options.promptText) {
  args.push("--prompt-text", options.promptText);
}

if (options.text) {
  args.push("--tts-text", options.text);
} else {
  args.push("--target-text", options.targetText);
}

args.push("--output", output);

const result = spawnSync(PYTHON, args, {
  cwd: ROOT,
  stdio: "inherit",
});

if (result.status !== 0) {
  process.exit(result.status ?? 1);
}

if (!options.keepMeta) {
  removeSidecarJson(output);
}

console.log(`Wrote ${output}`);
