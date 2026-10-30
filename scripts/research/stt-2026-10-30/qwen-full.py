"""2026-10-30 实验复现配方；从项目根运行，前置条件见同目录 README"""
import os
os.environ['HF_HUB_OFFLINE']='1'
os.environ['OMP_NUM_THREADS']='4'
import json,time,resource,sys,threading,importlib.metadata
from pathlib import Path
import mlx.core as mx
import soundfile as sf
kind=sys.argv[1]
root=Path('data/outputs/priority-stt-2026-10-30')
models=json.loads(Path('data/outputs/mlx-probe-2026-10-30/models.json').read_text())
model_info=next(m for m in models if ('Qwen' in m['repo'])==(kind=='qwen'))
manifest=json.loads(Path('data/input/fair-2026-10-30/manifest.json').read_text())
cases=manifest['samples']
speed=[]
for group,n in [('zh',8),('mixed',8),('en',4)]: speed += [c for c in cases if c['group']==group][:n]
cases=[dict(c,repeat=0) for c in cases]+[dict(c,repeat=i) for i in range(1,4) for c in speed]
(root/'cases.json').write_text(json.dumps(cases,ensure_ascii=False,indent=2))
def read(path):
 a,sr=sf.read(path,dtype='float32'); assert sr==16000 and a.ndim==1
 return a
samples=[read(c['audio']) for c in cases]
warm_audio=read('data/input/zh-clean-001.wav')
out=dict(engine=kind,model=model_info,versions={p:importlib.metadata.version(p) for p in ['mlx','mlx-audio','mlx-whisper','soundfile']},rows=[])
def save():
 out.update(peak_rss_mib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss/1024**2,mlx_peak_bytes=mx.get_peak_memory())
 (root/f'{kind}.json').write_text(json.dumps(out,ensure_ascii=False,indent=2))
def guarded(fn):
 # Hard process exit also terminates native work; existing rows are already on disk
 timer=threading.Timer(90,lambda:os._exit(124));timer.daemon=True;timer.start()
 try:
  start=time.perf_counter();result=fn();mx.synchronize();return result,time.perf_counter()-start
 finally:timer.cancel()
def load_model():
 global run
 if kind=='qwen':
  from mlx_audio.stt import load
  model=load(model_info['path'])
  run=lambda audio:model.generate(audio,max_tokens=256,temperature=0).text
 else:
  import mlx_whisper
  from mlx_whisper.transcribe import ModelHolder
  ModelHolder.get_model(model_info['path'],mx.float16)
  run=lambda audio:mlx_whisper.transcribe(audio,path_or_hf_repo=model_info['path'],temperature=0,condition_on_previous_text=False,verbose=None)['text']
try:
 _,out['load_seconds']=guarded(load_model);save()
 _,out['warm_seconds']=guarded(lambda:run(warm_audio));save()
 for c,a in zip(cases,samples):
  text,elapsed=guarded(lambda:run(a))
  row=dict(case_id=c['case_id'],repeat=c['repeat'],reference=c['reference'],text=text,seconds=elapsed,audio_seconds=c['duration'])
  out['rows'].append(row);save();print(json.dumps(row,ensure_ascii=False),flush=True)
 out['completed']=len(out['rows'])==len(cases);save()
except Exception as e:
 out['error']=repr(e);save();raise
