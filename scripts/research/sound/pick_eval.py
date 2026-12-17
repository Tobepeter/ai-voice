"""AI 替 tobe 挑素材：按 configs/sound/pick.yaml，每种动物把 seek-asset 板里的候选和 earshot 做的一条一起 rank，
再 describe 每条（看形状、底噪、标签）、realness；earshot 排第一的就是 AI 的选择

  .temp/playground/earshot/.venv/bin/python scripts/research/sound/pick_eval.py

板里的音频先从 seek-asset 本机服务取到 audio_dir（seek-asset ls <板> --json 的 src）。输出 data/outputs/sound/pick/
"""
from __future__ import annotations

import yaml

from common import OUT, ROOT, api, rel, save

cfg = yaml.safe_load((ROOT / 'configs/sound/pick.yaml').read_text())
src = ROOT / cfg['audio_dir']
out_dir = OUT / 'pick'
out_dir.mkdir(parents=True, exist_ok=True)
rows = []
for key, a in cfg['animals'].items():
    cands = {code: next(src.glob(f'{code}.*')) for code in a['codes']}
    made = out_dir / f'made-{key}.wav'
    r = api.make(a['make'], str(made))
    cands['made'] = made
    made_info = {'sound': r.get('sound'), 'unknown': r.get('unknown')}
    ranked = api.rank([str(p) for p in cands.values()], a['say'])['results']
    by_path = {str(p): code for code, p in cands.items()}
    items = []
    for i, x in enumerate(ranked):
        code = by_path[x['path']]
        d = api.describe(x['path'])
        rl = api.realness(x['path'])
        items.append({'code': code, 'file': rel(x['path']), 'rank': i + 1, 'verdict': x['verdict'], 'z': round(x['z'], 2),
                      'dur': round(d['duration'], 2), 'shape': d.get('shape'), 'p_real': round(rl['p_real'], 2),
                      'like': [t['term'] for t in d.get('top_tags', [])[:3]], 'summary': d.get('summary')})
    rows.append({'animal': key, 'name': a['name'], 'say': a['say'], 'made': made_info, 'items': items,
                 'pick': items[0]['code'], 'tobe': cfg.get('picked', {}).get(key)})
    print(a['name'], ' > '.join(f"{it['code']}({it['verdict']},{it['z']})" for it in items), made_info, flush=True)
save(out_dir / 'results.json', rows)
