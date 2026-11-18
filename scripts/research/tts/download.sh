#!/bin/zsh
# 依次下载 TTS 横评要用的 MLX 权重到 HF 全局缓存，固定 revision
HF="$(cd "$(dirname "$0")/../../.." && pwd)/.venv/bin/hf"
for item in \
  mlx-community/OmniVoice-bf16@8fb0b754ca \
  mlx-community/Qwen3-TTS-12Hz-1.7B-Base-8bit@e7dd058565 \
  mlx-community/VoxCPM2-8bit@d52725898a \
  vanch007/mlx-indextts2-2.5-8bit@3170ceff80 \
  mlx-community/Qwen3-TTS-12Hz-1.7B-VoiceDesign-8bit@f90d617701; do
  repo=${item%@*}; rev=${item#*@}
  full=$(curl -s -m 30 "https://huggingface.co/api/models/$repo/revision/$rev" | python3 -c "import json,sys; print(json.load(sys.stdin)['sha'])")
  start=$(date +%s)
  # 网络偶尔读超时，最多试 5 次；已经下好的文件会跳过
  for attempt in 1 2 3 4 5; do
    HF_HUB_DOWNLOAD_TIMEOUT=120 HF_HUB_ETAG_TIMEOUT=60 $HF download $repo --revision $full >/dev/null 2>&1 && { echo "OK $repo $full $(( $(date +%s) - start ))s 第 $attempt 次"; break; }
    [ $attempt = 5 ] && echo "FAIL $repo"
  done
done
echo DONE
