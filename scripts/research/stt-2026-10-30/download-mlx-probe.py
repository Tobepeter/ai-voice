"""2026-10-30 实验复现配方；从项目根运行，前置条件见同目录 README"""
import json,time,os
os.environ['HF_HUB_DISABLE_XET']='1'
from huggingface_hub import snapshot_download
from pathlib import Path
Path('data/outputs/mlx-probe-2026-10-30').mkdir(parents=True,exist_ok=True)
rows=[]
for repo,rev in [('mlx-community/Qwen3-ASR-0.6B-8bit','89e96d92ba34aca20b3e29fb10cc284097d1219f'),('mlx-community/whisper-large-v3-turbo','a4aaeec0636e6fef84abdcbe3544cb2bf7e9f6fb')]:
 start=time.time(); print('START',repo,flush=True)
 path=snapshot_download(repo,revision=rev,max_workers=2)
 rows.append(dict(repo=repo,revision=rev,path=path,download_seconds=time.time()-start))
 Path('data/outputs/mlx-probe-2026-10-30/models.json').write_text(json.dumps(rows,indent=2))
 print('DONE',repo,flush=True)
