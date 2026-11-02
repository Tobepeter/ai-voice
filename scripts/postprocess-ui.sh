#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
export PYTHONPATH="$PWD/src${PYTHONPATH:+:$PYTHONPATH}"
exec .temp/playground/mlx-stt/.venv/bin/python -m ai_voice.web.postprocess "$@"
