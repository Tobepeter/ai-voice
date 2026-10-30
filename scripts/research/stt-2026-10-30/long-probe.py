"""2026-10-30 实验复现配方；从项目根运行，前置条件见同目录 README"""
import os
for key in ['OMP_NUM_THREADS','MKL_NUM_THREADS','OPENBLAS_NUM_THREADS','VECLIB_MAXIMUM_THREADS']:os.environ[key]='4'
os.environ['HF_HUB_OFFLINE']='1'
import json,time,sys,resource
from pathlib import Path
import soundfile as sf
sys.path.insert(0,'scripts')
name=sys.argv[1];r=Path('data/outputs/priority-stt-2026-10-30');vad=json.loads((r/'vad.json').read_text());v={c['case_id']:c for c in vad['rows']}
t=time.perf_counter()
if name=='qwen':
 import mlx.core as mx
 from mlx_audio.stt import load
 model=load(json.loads(Path('data/outputs/mlx-probe-2026-10-30/models.json').read_text())[0]['path'])
 def transcribe(a):return model.generate(a,max_tokens=256,temperature=0).text
else:
 from fair_stt_worker import Engine
 engine=Engine('sherpa-onnx' if name=='sherpa' else 'fun-asr-nano','sensevoice-int8-2024-07-17' if name=='sherpa' else 'fun-asr-nano-2512','cpu')
 def transcribe(a):return engine.transcribe(a)[0]
out=dict(engine=name,load_seconds=time.perf_counter()-t,rows=[])
a,s=sf.read('data/input/zh-clean-001.wav',dtype='float32');transcribe(a)
for c in json.loads(Path('data/input/priority-stt-2026-10-30/manifest.json').read_text()):
 a,s=sf.read(c['audio'],dtype='float32')
 for mode in ['fixed30','vad']:
  if mode=='fixed30':bounds=[(i,min(i+30*s,len(a))) for i in range(0,len(a),30*s)]
  else:
   bounds=[]
   for b,e in v[c['case_id']]['bounds_ms']:
    b=max(0,int(b*16)-3200);e=min(len(a),int(e*16)+3200)
    if bounds and b<bounds[-1][1]:bounds[-1]=(bounds[-1][0],max(e,bounds[-1][1]))
    else:bounds.append((b,e))
  chunks=[];t=time.perf_counter()
  for b,e in bounds:
   t0=time.perf_counter();text=transcribe(a[b:e]);chunks.append(dict(start=b/s,end=e/s,text=text,seconds=time.perf_counter()-t0))
  row=dict(case_id=c['case_id'],mode=mode,seconds=time.perf_counter()-t,vad_seconds=v[c['case_id']]['seconds'] if mode=='vad' else 0,text=' '.join(x['text'] for x in chunks),chunks=chunks)
  out['rows'].append(row);out['peak_rss_mib']=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss/1024**2
  if name=='qwen':out['mlx_peak_bytes']=mx.get_peak_memory()
  (r/f'long-{name}.json').write_text(json.dumps(out,ensure_ascii=False,indent=2));print(name,c['case_id'],mode,row['seconds'],flush=True)
