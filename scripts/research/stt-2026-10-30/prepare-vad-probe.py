"""2026-10-30 实验复现配方；从项目根运行，前置条件见同目录 README"""
import json,hashlib,subprocess
from pathlib import Path
import numpy as np,soundfile as sf
root=Path('data/input/priority-stt-2026-10-30');root.mkdir(exist_ok=True)
m=json.loads(Path('data/input/fair-2026-10-30/manifest.json').read_text())['samples']
selected=[c for c in m if c['group']=='zh'][:20]
arrays=[np.zeros(16000*3,dtype='float32')];pos=3.;timeline=[]
for c in selected:
 a,s=sf.read(c['audio'],dtype='float32');assert s==16000
 timeline.append(dict(case_id=c['case_id'],start=pos,end=pos+len(a)/16000,reference=c['reference']));arrays.extend([a,np.zeros(16000*2,dtype='float32')]);pos+=len(a)/16000+2
sf.write(root/'zh-controlled.wav',np.concatenate(arrays),16000,subtype='PCM_16')
(root/'zh-controlled.txt').write_text(''.join(c['reference'] for c in selected))
(root/'zh-controlled-timeline.json').write_text(json.dumps(timeline,ensure_ascii=False,indent=2))
subprocess.run(['ffmpeg','-v','error','-y','-i','.temp/files/voice-reference-sources/samples/librivox-alice-00-128kb.mp3','-ar','16000','-ac','1',str(root/'alice-natural.wav')],check=True)
longs=[]
for name,ref in [('zh-controlled',(root/'zh-controlled.txt').read_text()),('alice-natural',None)]:
 p=root/f'{name}.wav';info=sf.info(p);longs.append(dict(case_id=name,audio=str(p),reference=ref,duration=info.duration,sha256=hashlib.sha256(p.read_bytes()).hexdigest(),kind='controlled_concatenation' if name.startswith('zh') else 'natural_continuous'))
(root/'manifest.json').write_text(json.dumps(longs,ensure_ascii=False,indent=2));print(longs)
