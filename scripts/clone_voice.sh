#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
PYTHON="$ROOT/external/CosyVoice/.venv/bin/python"
RUNNER="$ROOT/scripts/run_cosyvoice.py"
DOWNLOADS="${HOME}/Downloads"

voice=""
text=""
target_text=""
output=""
text_frontend="--no-text-frontend"
keep_meta="false"

usage() {
  cat <<'EOF'
Usage:
  bash scripts/clone_voice.sh --voice <audio> --text <text> [--output <wav>] [--keep-meta]
  bash scripts/clone_voice.sh --voice <audio> --target-text <txt> [--output <wav>] [--keep-meta]

Examples:
  bash scripts/clone_voice.sh \
    --voice data/input/voice-cloning/refs/user-tobe/tobe-voice.wav \
    --text '你好，这是一次快速声音克隆测试。'

  bash scripts/clone_voice.sh \
    --voice data/input/voice-cloning/refs/user-tobe/tobe-voice.wav \
    --target-text data/input/voice-cloning/texts/zh-basic.txt

Notes:
  If --output is omitted, output goes to ~/Downloads.
  Default output name is voice-YYYYMMDD-HHMMSS.wav.
  Metadata JSON is deleted by default. Use --keep-meta to keep it.
  If there is no same-name .txt for the voice file, SenseVoice creates .auto.txt.
EOF
}

slugify() {
  printf '%s' "$1" \
    | tr '/[:space:]' '--' \
    | tr -cd '[:alnum:]_.-'
}

while [[ $# -gt 0 ]]; do
  case "$1" in
    --voice)
      voice="${2:-}"
      shift 2
      ;;
    --text)
      text="${2:-}"
      shift 2
      ;;
    --target-text)
      target_text="${2:-}"
      shift 2
      ;;
    --output)
      output="${2:-}"
      shift 2
      ;;
    --text-frontend)
      text_frontend="--text-frontend"
      shift
      ;;
    --no-text-frontend)
      text_frontend="--no-text-frontend"
      shift
      ;;
    --keep-meta)
      keep_meta="true"
      shift
      ;;
    -h|--help)
      usage
      exit 0
      ;;
    *)
      echo "Unknown argument: $1" >&2
      usage >&2
      exit 2
      ;;
  esac
done

if [[ -z "$voice" ]]; then
  echo "Missing --voice" >&2
  usage >&2
  exit 2
fi

if [[ -n "$text" && -n "$target_text" ]]; then
  echo "Use either --text or --target-text, not both" >&2
  usage >&2
  exit 2
fi

if [[ -z "$text" && -z "$target_text" ]]; then
  echo "Missing --text or --target-text" >&2
  usage >&2
  exit 2
fi

cmd=("$PYTHON" "$RUNNER" "$text_frontend" --prompt-wav "$voice")

if [[ -n "$text" ]]; then
  cmd+=(--tts-text "$text")
else
  cmd+=(--target-text "$target_text")
fi

if [[ -n "$output" ]]; then
  cmd+=(--output "$output")
else
  timestamp="$(date +%Y%m%d-%H%M%S)"
  output="$DOWNLOADS/voice-${timestamp}.wav"
  cmd+=(--output "$output")
fi

cd "$ROOT"
"${cmd[@]}"

if [[ "$keep_meta" != "true" ]]; then
  rm -f "${output%.*}.json"
fi

printf 'Wrote %s\n' "$output"
