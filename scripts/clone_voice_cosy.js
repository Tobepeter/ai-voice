#!/usr/bin/env node
import { spawnSync } from "node:child_process";
import { existsSync, rmSync } from "node:fs";
import { dirname, resolve } from "node:path";
import { fileURLToPath } from "node:url";
import { Command } from "commander";

const ROOT = resolve(dirname(fileURLToPath(import.meta.url)), "..");
const PYTHON = resolve(ROOT, "external/CosyVoice/.venv/bin/python");
const RUNNER = resolve(ROOT, "scripts/run_cosyvoice.py");
const DEFAULT_VOICE = "data/input/voice-cloning/refs/user/tobe-voice.wav";
const MODEL_ALIASES = {
  v2: {
    modelDir: "pretrained_models/CosyVoice2-0.5B",
    promptPrefix: "",
  },
  v3: {
    modelDir: "pretrained_models/Fun-CosyVoice3-0.5B",
    promptPrefix: "You are a helpful assistant.<|endofprompt|>",
  },
};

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
  .name("clone_voice_cosy")
  .description("Generate a cloned voice sample with CosyVoice")
  .option("--model <v2|v3>", "CosyVoice model alias", "v2")
  .option("--model-dir <dir>", "explicit CosyVoice model directory")
  .option("--text <text>", "text to synthesize")
  .option("--target-text <txt>", "read text to synthesize from a file")
  .option("--voice <audio>", "reference voice audio", DEFAULT_VOICE)
  .option("--output <wav>", "output wav path", `~/Downloads/voice-cosy-${timestamp()}.wav`)
  .option("--keep-meta", "keep sidecar JSON metadata", false)
  .option("--text-frontend", "enable CosyVoice text frontend")
  .option("--no-text-frontend", "disable CosyVoice text frontend")
  .addHelpText(
    "after",
    `
Examples:
  $ node scripts/clone_voice_cosy.js --text '你好，这是一次声音克隆测试。'
  $ node scripts/clone_voice_cosy.js --model v3 --text '你好，这是一次 CosyVoice3 测试。'
  $ node scripts/clone_voice_cosy.js --target-text data/input/voice-cloning/texts/zh-basic.txt
  $ node scripts/clone_voice_cosy.js --voice data/input/voice-cloning/refs/user/eating-voice.wav --text '你好，这是一次指定参考声音的测试。'
  $ node scripts/clone_voice_cosy.js --text '保留元数据。' --output ~/Downloads/cosy-test.wav --keep-meta

Notes:
  Defaults use data/input/voice-cloning/refs/user/tobe-voice.wav
  --model v2 uses pretrained_models/CosyVoice2-0.5B
  --model v3 uses pretrained_models/Fun-CosyVoice3-0.5B and adds the CosyVoice3 prompt prefix
  If no same-name .txt exists, the Python runner can create .auto.txt with SenseVoice
`,
  );

program.parse();

const options = program.opts();
const model = MODEL_ALIASES[options.model];
if (!model && !options.modelDir) {
  program.error("--model must be v2 or v3, or provide --model-dir");
}
if (options.text && options.targetText) {
  program.error("Use either --text or --target-text, not both");
}
if (!options.text && !options.targetText) {
  program.error("Missing --text or --target-text");
}

const args = [
  RUNNER,
  "--model-dir",
  options.modelDir ?? model.modelDir,
  options.textFrontend ? "--text-frontend" : "--no-text-frontend",
  "--prompt-wav",
  options.voice,
];

if (!options.modelDir && model.promptPrefix) {
  args.push("--prompt-prefix", model.promptPrefix);
}

if (options.text) {
  args.push("--tts-text", options.text);
} else {
  args.push("--target-text", options.targetText);
}

const output = expandHome(options.output);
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
