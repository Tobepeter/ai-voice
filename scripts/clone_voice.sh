#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"

echo "scripts/clone_voice.sh is kept as a compatibility alias." >&2
echo "Use scripts/clone_voice_cosy.sh or scripts/clone_voice_qwen.sh for new tests." >&2

exec "$ROOT/scripts/clone_voice_cosy.sh" "$@"
