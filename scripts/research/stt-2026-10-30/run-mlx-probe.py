"""2026-10-30 实验复现配方；从项目根运行，前置条件见同目录 README"""
import subprocess,json,time
from pathlib import Path
root=Path('data/outputs/mlx-probe-2026-10-30')
for kind in ['qwen','whisper']:
 start=time.time()
 with (root/f'{kind}.log').open('w') as log:
  try:
   p=subprocess.run(['.temp/playground/mlx-stt/.venv/bin/python','-u','scripts/research/stt-2026-10-30/mlx-probe.py',kind],stdout=log,stderr=subprocess.STDOUT,timeout=600)
   status={'exit_code':p.returncode}
  except subprocess.TimeoutExpired: status={'exit_code':124,'timeout':600}
 status['wall_seconds']=time.time()-start
 (root/f'{kind}-process.json').write_text(json.dumps(status,indent=2))
 print(kind,status,flush=True)
