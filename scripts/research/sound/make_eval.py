"""earshot 做音效：按 configs/sound/make.yaml 逐条 make，再用 earshot 自己的耳朵听一遍（match 原话、realness）

  .temp/playground/earshot/.venv/bin/python scripts/research/sound/make_eval.py

输出 data/outputs/sound/make/<id>.wav 和 results.json（不进 Git）
"""
from __future__ import annotations

import time

import yaml

from common import OUT, ROOT, api, rel, save

cfg = yaml.safe_load((ROOT / 'configs/sound/make.yaml').read_text())
out_dir = OUT / 'make'
out_dir.mkdir(parents=True, exist_ok=True)
rows = []
for g in cfg['groups']:
    for c in g['cases']:
        wav = out_dir / f"{c['id']}.wav"
        row = {'group': g['key'], 'id': c['id'], 'want': c['want'], 'expect': c['expect']}
        t = time.time()
        try:
            r = api.make(c['want'], str(wav))
        except Exception as e:  # 做不了时 earshot 抛错，原话记下
            row.update(made=False, error=f'{type(e).__name__}: {e}', make_s=round(time.time() - t, 2))
            rows.append(row)
            print(f"{c['id']:12s} ✗ {row['error'][:100]}", flush=True)
            continue
        take = (r.get('takes') or [{}])[0]
        row.update(made=True, make_s=round(time.time() - t, 2), file=rel(wav), sound=r.get('sound'),
                   summary=r.get('summary'), why=r.get('why'), unknown=r.get('unknown'), also=r.get('also'),
                   dur_s=take.get('dur_s'), checks=take.get('checks'))
        m = api.match(str(wav), c['want'])
        row.update(self_verdict=m['verdict'], self_z=round(m['z'], 2), self_validated=m.get('validated'),
                   heard_as=[v['term'] for v in m.get('closest_vocab', [])[:3]])
        rl = api.realness(str(wav))
        row.update(realness=rl.get('verdict') or rl.get('label'), p_real=rl.get('p_real'))
        rows.append(row)
        print(f"{c['id']:12s} {r.get('sound')!s:22s} unknown={r.get('unknown')} self={m['verdict']} "
              f"real={row['p_real']}", flush=True)
save(out_dir / 'results.json', rows)
