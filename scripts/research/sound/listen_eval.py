"""earshot 听声音：按 configs/sound/listen.yaml，用 ESC-50 真实录音考 match / rank / find / realness / describe

  .temp/playground/earshot/.venv/bin/python scripts/research/sound/listen_eval.py [match rank find realness describe]

ESC-50 第一个分片（HF ashraq/esc50 的 data/train-00000-*.parquet，1000 条）放在 .temp/data/esc50/train-00000.parquet，
用到的录音解到 .temp/data/esc50/wav/；find 拼的长录音和 realness 做的声音放 data/outputs/sound/listen/，都不进 Git
"""
from __future__ import annotations

import random
import sys
import time
from collections import defaultdict

import numpy as np
import pyarrow.parquet as pq
import soundfile as sf
import yaml

from common import OUT, ROOT, api, rel, save

cfg = yaml.safe_load((ROOT / 'configs/sound/listen.yaml').read_text())
CLS = cfg['classes']
ESC = ROOT / '.temp/data/esc50'
WAV = ESC / 'wav'
out_dir = OUT / 'listen'
out_dir.mkdir(parents=True, exist_ok=True)
parts = sys.argv[1:] or ['match', 'rank', 'find', 'realness', 'describe']


def load_clips():
    """每类按文件名排序取前 per_class 条（另多取几条给 find 用），解成 wav"""
    WAV.mkdir(parents=True, exist_ok=True)
    t = pq.read_table(ESC / 'train-00000.parquet')
    by = defaultdict(list)
    for r in sorted(t.to_pylist(), key=lambda r: r['filename']):
        by[r['category']].append(r)
    clips = {}
    for cat, rows in by.items():
        clips[cat] = []
        for r in rows[:cfg['per_class'] + 4]:
            p = WAV / r['filename']
            if not p.exists():
                p.write_bytes(r['audio']['bytes'])
            clips[cat].append(p)
    return clips


clips = load_clips()
test = {c: v[:cfg['per_class']] for c, v in clips.items()}
spare = {c: v[cfg['per_class']:] for c, v in clips.items()}
rng = random.Random(0)
result = {}


def timed(fn, *a, **k):
    t = time.time()
    r = fn(*a, **k)
    return r, time.time() - t


if 'match' in parts:
    rows = []
    for cat, paths in test.items():
        far_pool = [c for c in CLS if c not in (cat, CLS[cat]['near'])]
        for p in paths:
            far = rng.choice(far_pool)
            for kind, c in (('right', cat), ('near', CLS[cat]['near']), ('far', far)):
                m, s = timed(api.match, str(p), CLS[c]['say'])
                rows.append({'file': rel(p), 'cat': cat, 'kind': kind, 'query': CLS[c]['say'],
                             'verdict': m['verdict'], 'z': round(m['z'], 2), 's': round(s, 3)})
    result['match'] = rows
    print('match', len(rows), flush=True)

if 'rank' in parts:
    rows = []
    for cat, paths in test.items():
        for p in paths:
            others = rng.sample([c for c in CLS if c != cat], 4)
            cands = [p] + [rng.choice(test[o]) for o in others]
            rng.shuffle(cands)
            r, s = timed(api.rank, [str(x) for x in cands], CLS[cat]['say'])
            order = [x.get('path') or x.get('file') for x in r.get('results', r.get('ranked', []))]
            pos = next((i for i, x in enumerate(order) if str(x).endswith(p.name)), None)
            rows.append({'cat': cat, 'file': rel(p), 'pos': pos, 's': round(s, 3)})
    result['rank'] = rows
    print('rank', len(rows), flush=True)

if 'find' in parts:
    rows = []
    fcfg = cfg['find']
    for i in range(cfg['find_cases']):
        bed_cat = fcfg['beds'][i % len(fcfg['beds'])]
        target = fcfg['targets'][i % len(fcfg['targets'])]
        sr = 44100
        bed = np.concatenate([sf.read(str(rng.choice(clips[bed_cat])), always_2d=False)[0] for _ in range(12)])
        bed = bed[:60 * sr] * 0.5
        distract = rng.sample([c for c in CLS if c not in (target, bed_cat, CLS[target]['near'])], 4)
        events = [('target', target)] * 3 + [('other', d) for d in distract]
        rng.shuffle(events)
        slots = sorted(rng.sample(range(1, 11), len(events)))     # 每个事件占 5 秒一格，互不重叠
        truth = []
        for (kind, c), slot in zip(events, slots):
            x, _ = sf.read(str(rng.choice(spare[c] or clips[c])), always_2d=False)
            x = x[:5 * sr]
            at = slot * 5 * sr
            bed[at:at + len(x)] += x
            truth.append({'kind': kind, 'cat': c, 'start': slot * 5, 'end': slot * 5 + len(x) / sr})
        bed /= max(1.0, np.abs(bed).max() / 0.95)
        wav = out_dir / f'find-{i:02d}.wav'
        sf.write(str(wav), bed, sr)
        r, s = timed(api.find, str(wav), CLS[target]['say'], top=3)
        hits = []
        for seg in r.get('results', r.get('segments', []))[:3]:
            a, b = seg.get('start'), seg.get('end')
            ev = next((t for t in truth if a < t['end'] + 1 and b > t['start'] - 1), None)
            hits.append({'start': a, 'end': b, 'kind': ev['kind'] if ev else 'bed', 'cat': ev['cat'] if ev else bed_cat})
        rows.append({'file': rel(wav), 'bed': bed_cat, 'target': target, 'query': CLS[target]['say'],
                     'truth': truth, 'hits': hits, 's': round(s, 2)})
        print('find', i, target, [h['kind'] for h in hits], flush=True)
    result['find'] = rows

if 'realness' in parts:
    rows = []
    for cat, want in cfg['realness'].items():
        for p in test[cat]:
            r = api.realness(str(p))
            rows.append({'cat': cat, 'truth': 'real', 'file': rel(p), 'p_real': r.get('p_real'),
                         'verdict': r.get('verdict') or r.get('label')})
        for seed in range(cfg['per_class']):
            wav = out_dir / f'made-{cat}-{seed}.wav'
            try:
                api.make(want, str(wav), seed=seed)
            except Exception as e:
                print('make failed', cat, e)
                continue
            r = api.realness(str(wav))
            rows.append({'cat': cat, 'truth': 'made', 'file': rel(wav), 'p_real': r.get('p_real'),
                         'verdict': r.get('verdict') or r.get('label')})
    result['realness'] = rows
    print('realness', len(rows), flush=True)

if 'describe' in parts:
    rows = []
    for cat, paths in test.items():
        r, s = timed(api.describe, str(paths[0]))
        rows.append({'cat': cat, 'file': rel(paths[0]), 'summary': r.get('summary'), 's': round(s, 2),
                     'top': [t['term'] for t in (r.get('top_tags') or [])[:5]],
                     'audioset': [a['label'] for a in (r.get('audioset') or [])[:5]]})
    result['describe'] = rows
    print('describe', len(rows), flush=True)

old = {}
res_path = out_dir / 'results.json'
if res_path.exists():
    import json
    old = json.loads(res_path.read_text())
old.update(result)
save(res_path, old)
