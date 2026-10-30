"""2026-10-30 实验复现配方；从项目根运行，前置条件见同目录 README"""
import os
for key in ['OMP_NUM_THREADS','MKL_NUM_THREADS','OPENBLAS_NUM_THREADS','VECLIB_MAXIMUM_THREADS']:os.environ[key]='4'
import json,time,resource,hashlib
from pathlib import Path
import soundfile as sf
from funasr import AutoModel
import torch
torch.set_num_threads(4);torch.set_num_interop_threads(1)
r=Path('data/outputs/priority-stt-2026-10-30');p=Path.home()/'.cache/modelscope/hub/models/iic/speech_fsmn_vad_zh-cn-16k-common-pytorch'
t=time.perf_counter();model=AutoModel(model=str(p),device='cpu',ncpu=4,disable_update=True,disable_pbar=True,disable_log=True,max_single_segment_time=30000);load=time.perf_counter()-t
cases=json.loads(Path('data/input/fair-2026-10-30/manifest.json').read_text())['samples']+json.loads(Path('data/input/priority-stt-2026-10-30/manifest.json').read_text());rows=[]
for c in cases:
 a,s=sf.read(c['audio'],dtype='float32');t=time.perf_counter();result=model.generate(input=a,cache={},disable_pbar=True);elapsed=time.perf_counter()-t
 bounds=result[0]['value'] if result else []
 assert all(0<=b<e<=len(a)/16+30 for b,e in bounds),bounds
 rows.append(dict(case_id=c['case_id'],audio=c['audio'],duration=len(a)/s,bounds_ms=bounds,seconds=elapsed))
 (r/'vad.json').write_text(json.dumps(dict(load_seconds=load,model=str(p),model_sha256=hashlib.sha256((p/'model.pt').read_bytes()).hexdigest(),peak_rss_mib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss/1024**2,rows=rows),ensure_ascii=False,indent=2))
print('VAD complete',len(rows))
