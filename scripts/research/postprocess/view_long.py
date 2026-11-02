"""把长文整理结果渲染成一页 HTML，并排对比整段处理和切块处理；从项目根运行

用法：.venv/bin/python scripts/research/postprocess/view_long.py [配置名 ...]
读取 data/outputs/postprocess/long-<配置名>.json，不写配置名时读取全部，输出 data/outputs/postprocess/long.html（Git 不包含）
原文里标红的是应被删掉的改口内容（must_not），输出里标红表示没删掉
"""
import html
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from materials import OUT, load_long

esc = html.escape
MODES = {"whole": "整段", "chunk": "切块"}


def marked(s, terms):
    out = esc(s)
    for t in terms:
        out = out.replace(esc(t), f'<mark>{esc(t)}</mark>')
    return out


def run_card(mode, r, must_not):
    status = ('<span class="ok">通过</span>' if not r["fails"]
              else ''.join(f'<span class="fail">{esc(f)}</span>' for f in r["fails"]))
    detail = ""
    if mode != "whole":
        chunks = ''.join(f'<li>{"<span class=\"tag\">追问重来</span>" if again else ""}{marked(c, must_not)}</li>'
                         for c, again in zip(r["chunk_outputs"], r["retried"]))
        detail = f"""<details><summary>逐块输出（{sum(r['retried'])} 块追问重来）</summary>
<ol class="chunks out">{chunks}</ol></details>"""
    return f"""<div class="card">
<div class="head"><b>{MODES[mode]}</b><span class="meta">字数比 {r['ratio']} · {r['paragraphs']} 段 · 说完再等 {r['tail_seconds']}s · 共 {r['total']}s</span></div>
<div class="status">{status}</div>
<div class="text">{marked(r['output'], must_not)}</div>
{detail}</div>"""


paths = [OUT / f"long-{n}.json" for n in sys.argv[1:]] or sorted(OUT.glob("long-*.json"))
runs = [json.loads(p.read_text()) for p in paths]
sections, nav = [], []
for case in load_long():
    must_not = case.get("must_not", [])
    first = next(r for r in runs[0]["results"] if r["id"] == case["id"])
    chunks = ''.join(f'<li>{"<span class=\"tag\">列举</span>" if c["list"] else ""}{marked(c["text"], must_not)}</li>'
                     for c in first["chunks"])
    models = []
    for data in runs:
        result = next(r for r in data["results"] if r["id"] == case["id"])
        passed = sum(not r["fails"] for r in result["runs"].values())
        cards = ''.join(run_card(m, result["runs"][m], must_not) for m in MODES)
        models.append(f"""<h3>{esc(data['model']['name'])}<span class="count">{passed}/{len(MODES)} 通过</span></h3>
<div class="grid">{cards}</div>""")
    lo, hi = case["paragraphs"]
    nav.append(f'<a href="#{case["id"]}">{esc(case["topic"])}</a>')
    sections.append(f"""<section id="{case['id']}">
<h2>{esc(case['topic'])}<span class="count">{case['id']} · {len(case['input'])} 字 · 期望 {lo}–{hi} 段</span></h2>
<div class="source">{marked(case['input'], must_not)}</div>
<details><summary>切成 {len(first['chunks'])} 块：标「列举」的提示模型排成列表，其余提示保持句子；话题起头的块和列举块前面另起一段</summary><ol class="chunks">{chunks}</ol></details>
{''.join(models)}
</section>""")

page = f"""<!doctype html>
<html lang="zh-CN"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>长文整理对比</title>
<style>
:root {{ --bg:#f7f7f5; --card:#fff; --sub:#fafaf9; --text:#1f2328; --muted:#6b7280; --line:#e5e7eb; --ok:#047857; --ok-bg:#d1fae5; --bad:#b91c1c; --bad-bg:#fee2e2; --mark:#fecaca; }}
@media (prefers-color-scheme: dark) {{ :root {{ --bg:#16181d; --card:#1e2128; --sub:#23262e; --text:#e6e6e6; --muted:#9ca3af; --line:#2f333b; --ok:#6ee7b7; --ok-bg:#064e3b; --bad:#fca5a5; --bad-bg:#4c1d1d; --mark:#7f1d1d; }} }}
* {{ box-sizing:border-box; }}
body {{ margin:0; background:var(--bg); color:var(--text); font:15px/1.7 -apple-system, "PingFang SC", "Helvetica Neue", sans-serif; }}
main {{ max-width:1400px; margin:0 auto; padding:32px 16px 64px; }}
h1 {{ font-size:24px; margin:0 0 4px; }}
.sub {{ color:var(--muted); margin:0 0 20px; }}
nav {{ display:flex; flex-wrap:wrap; gap:8px; margin-bottom:24px; }}
nav a {{ color:var(--text); text-decoration:none; border:1px solid var(--line); background:var(--card); border-radius:999px; padding:4px 12px; font-size:13px; }}
section {{ background:var(--card); border:1px solid var(--line); border-radius:12px; padding:20px; margin-bottom:24px; }}
h2 {{ font-size:18px; margin:0 0 12px; display:flex; flex-wrap:wrap; align-items:baseline; gap:10px; }}
h3 {{ font-size:15px; margin:20px 0 10px; display:flex; align-items:baseline; gap:10px; font-family:ui-monospace, Menlo, monospace; }}
.count {{ color:var(--muted); font-size:13px; font-weight:normal; font-family:-apple-system, "PingFang SC", sans-serif; }}
.source {{ background:var(--sub); border:1px solid var(--line); border-radius:8px; padding:12px 14px; }}
details {{ margin-top:8px; }}
summary {{ cursor:pointer; color:var(--muted); font-size:13px; }}
.chunks {{ margin:8px 0 0; padding-left:22px; font-size:14px; }}
.chunks li {{ margin-bottom:6px; }}
.chunks.out li {{ white-space:pre-wrap; }}
.grid {{ display:grid; grid-template-columns:repeat(auto-fit, minmax(300px, 1fr)); gap:12px; }}
.card {{ border:1px solid var(--line); border-radius:10px; padding:12px 14px; background:var(--sub); min-width:0; }}
.head {{ display:flex; flex-wrap:wrap; justify-content:space-between; gap:6px; }}
.meta {{ color:var(--muted); font-size:12px; }}
.status {{ margin:6px 0 10px; display:flex; flex-wrap:wrap; gap:4px; }}
.tag {{ font-size:12px; border-radius:6px; padding:1px 6px; margin-right:6px; color:var(--muted); border:1px solid var(--line); }}
.ok, .fail {{ font-size:12px; border-radius:6px; padding:1px 8px; }}
.ok {{ color:var(--ok); background:var(--ok-bg); }}
.fail {{ color:var(--bad); background:var(--bad-bg); }}
.text {{ white-space:pre-wrap; overflow-wrap:anywhere; }}
mark {{ background:var(--mark); color:inherit; border-radius:3px; padding:0 2px; }}
code {{ font-family:ui-monospace, Menlo, monospace; }}
</style></head><body><main>
<h1>长文整理对比</h1>
<p class="sub">{len(load_long())} 段口述 × {len(runs)} 个模型 × {len(MODES)} 种方式 · 原文标红是应删掉的改口内容，输出里标红表示没删掉 · 原样保留模型输出的换行和 Markdown</p>
<nav>{''.join(nav)}</nav>
{''.join(sections)}
</main></body></html>
"""
(OUT / "long.html").write_text(page)
print(OUT / "long.html")
