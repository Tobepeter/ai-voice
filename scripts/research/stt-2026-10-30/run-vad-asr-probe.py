"""2026-10-30 实验复现配方；从项目根运行，前置条件见同目录 README"""
import subprocess,json,time
from pathlib import Path
r=Path('data/outputs/priority-stt-2026-10-30')
for name in ['sherpa','nano','qwen']:
 py='.temp/playground/mlx-stt/.venv/bin/python' if name=='qwen' else '.venv/bin/python';t=time.time()
 with (r/f'vad-asr-{name}.log').open('w') as log:
  try:p=subprocess.run([py,'-u','scripts/research/stt-2026-10-30/vad-asr-probe.py',name],stdout=log,stderr=subprocess.STDOUT,timeout=600);code=p.returncode
  except subprocess.TimeoutExpired:code=124
 (r/f'vad-asr-{name}-process.json').write_text(json.dumps(dict(exit_code=code,wall_seconds=time.time()-t)))
 print(name,code,flush=True)
