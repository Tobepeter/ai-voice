"""2026-10-30 实验复现配方；从项目根运行，前置条件见同目录 README"""
import json,sys,statistics
from pathlib import Path
sys.path.insert(0,'scripts')
from fair_stt_report import score
r=Path('data/outputs/priority-stt-2026-10-30');m=json.loads(Path('data/input/fair-2026-10-30/manifest.json').read_text())['samples'];cases={c['case_id']:c for c in m};q=json.loads((r/'qwen.json').read_text());groups={};rows=[x for x in q['rows'] if x['repeat']==0]
for x in rows:
 c=cases[x['case_id']]
 if c['group']=='silence' or '[UNK]' in c['reference']:continue
 e,n=score(c['reference'],x['text'],c['group']);g=groups.setdefault(c['group'],[0,0]);g[0]+=e;g[1]+=n
v=json.loads((r/'vad.json').read_text());sil=[x for x in v['rows'] if x['case_id'] in cases and cases[x['case_id']]['group']=='silence'];empty=[x['case_id'] for x in v['rows'] if x['case_id'] in cases and cases[x['case_id']]['group']!='silence' and not x['bounds_ms']]
out=dict(qwen=dict(speech_seconds=sum(x['seconds'] for x in rows if cases[x['case_id']]['group']!='silence'),groups=groups,load_seconds=q['load_seconds'],warm_seconds=q['warm_seconds'],peak_rss_mib=q['peak_rss_mib'],mlx_peak_bytes=q['mlx_peak_bytes'],silence=[x for x in rows if cases[x['case_id']]['group']=='silence'],repeat_seconds=[sum(x['seconds'] for x in q['rows'] if x['repeat']==i) for i in range(1,4)]),vad=dict(silence=sil,empty_speech=empty,seconds=sum(x['seconds'] for x in v['rows'][:103])))
for name in ['sherpa','nano','qwen']:
 p=r/f'long-{name}.json'
 if not p.exists():continue
 d=json.loads(p.read_text());out['long-'+name]=[]
 ref=Path('data/input/priority-stt-2026-10-30/zh-controlled.txt').read_text()
 for x in d['rows']:
  out['long-'+name].append(dict(case_id=x['case_id'],mode=x['mode'],seconds=x['seconds']+x['vad_seconds'],segments=len(x['chunks']),errors=score(ref,x['text'],'zh') if x['case_id']=='zh-controlled' else None))
(r/'summary.json').write_text(json.dumps(out,ensure_ascii=False,indent=2));print(json.dumps(out,ensure_ascii=False,indent=2))
