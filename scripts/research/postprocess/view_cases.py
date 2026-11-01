"""把 configs/postprocess/cases.yaml 渲染成一页 HTML 方便阅读；从项目根运行

用法：.venv/bin/python scripts/research/postprocess/view_cases.py
输出 data/outputs/postprocess/cases.html（Git 不包含）
"""
import html
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from materials import OUT, load_categories, load_shots

esc = html.escape


def terms(items):
    if not items:
        return '<span class="none">—</span>'
    chips = []
    for item in items:
        alts = item if isinstance(item, list) else [item]
        chips.append('<span class="chip">' + ' <i>或</i> '.join(esc(a) for a in alts) + '</span>')
    return ''.join(chips)


def text(s):
    return esc(s).replace("\n", "<br>")


categories = load_categories()
total = sum(len(c["cases"]) for c in categories)
sections = []
for cat in categories:
    rows = []
    for case in cat["cases"]:
        want_list = case.get("list", cat["key"] == "list")
        rows.append(f"""<tr>
<td class="id">{esc(case['id'])}</td>
<td>{text(case['input'])}</td>
<td class="expect">{text(case['expect'])}</td>
<td>{terms(case['must'])}</td>
<td>{terms(case.get('must_not', []))}</td>
<td class="flag">{'是' if want_list else ''}</td>
</tr>""")
    sections.append(f"""<section id="{cat['key']}">
<h2>{esc(cat['name'])}<span class="count">{len(cat['cases'])} 条</span></h2>
<dl><dt>输入特征</dt><dd>{esc(cat['input'])}</dd><dt>期望行为</dt><dd>{esc(cat['expect'])}</dd></dl>
<div class="scroll"><table>
<thead><tr><th>ID</th><th>原文</th><th>参考输出</th><th>必须出现</th><th>不能出现</th><th>成列表</th></tr></thead>
<tbody>{''.join(rows)}</tbody>
</table></div>
</section>""")

shots = ''.join(f"<tr><td>{text(s['input'])}</td><td class=\"expect\">{text(s['output'])}</td></tr>" for s in load_shots())
nav = ''.join(f'<a href="#{c["key"]}">{esc(c["name"])} {len(c["cases"])}</a>' for c in categories)

page = f"""<!doctype html>
<html lang="zh-CN"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>后处理测试物料</title>
<style>
:root {{ --bg:#f7f7f5; --card:#fff; --text:#1f2328; --muted:#6b7280; --line:#e5e7eb; --chip:#eef2ff; --chip-text:#3730a3; --accent:#0f766e; }}
@media (prefers-color-scheme: dark) {{ :root {{ --bg:#16181d; --card:#1e2128; --text:#e6e6e6; --muted:#9ca3af; --line:#2f333b; --chip:#272b45; --chip-text:#c7d2fe; --accent:#5eead4; }} }}
* {{ box-sizing:border-box; }}
body {{ margin:0; background:var(--bg); color:var(--text); font:15px/1.6 -apple-system, "PingFang SC", "Helvetica Neue", sans-serif; }}
main {{ max-width:1100px; margin:0 auto; padding:32px 16px 64px; }}
h1 {{ font-size:24px; margin:0 0 4px; }}
.sub {{ color:var(--muted); margin:0 0 20px; }}
nav {{ display:flex; flex-wrap:wrap; gap:8px; margin-bottom:24px; }}
nav a {{ color:var(--text); text-decoration:none; border:1px solid var(--line); background:var(--card); border-radius:999px; padding:4px 12px; font-size:13px; }}
section {{ background:var(--card); border:1px solid var(--line); border-radius:12px; padding:20px; margin-bottom:20px; }}
h2 {{ font-size:18px; margin:0 0 12px; display:flex; align-items:baseline; gap:10px; }}
.count {{ color:var(--muted); font-size:13px; font-weight:normal; }}
dl {{ display:grid; grid-template-columns:auto 1fr; gap:4px 16px; margin:0 0 16px; }}
dt {{ color:var(--muted); }} dd {{ margin:0; }}
.scroll {{ overflow-x:auto; }}
table {{ width:100%; border-collapse:collapse; font-size:14px; }}
th {{ text-align:left; color:var(--muted); font-weight:500; border-bottom:1px solid var(--line); padding:6px 8px; white-space:nowrap; }}
td {{ border-bottom:1px solid var(--line); padding:8px; vertical-align:top; }}
tr:last-child td {{ border-bottom:none; }}
.id {{ color:var(--muted); font-family:ui-monospace, Menlo, monospace; white-space:nowrap; }}
.expect {{ color:var(--accent); }}
.flag {{ white-space:nowrap; }}
.chip {{ display:inline-block; background:var(--chip); color:var(--chip-text); border-radius:6px; padding:1px 6px; margin:0 4px 4px 0; font-size:13px; }}
.chip i {{ font-style:normal; opacity:.6; }}
.none {{ color:var(--muted); }}
</style></head><body><main>
<h1>转写后处理测试物料</h1>
<p class="sub">共 {total} 条，{len(categories)} 类 · 来源 configs/postprocess/cases.yaml</p>
<nav>{nav}<a href="#shots">示范对话 {len(load_shots())}</a></nav>
{''.join(sections)}
<section id="shots"><h2>示范对话<span class="count">fewshot.yaml · 与用例不重叠</span></h2>
<div class="scroll"><table><thead><tr><th>原文</th><th>示范输出</th></tr></thead><tbody>{shots}</tbody></table></div></section>
</main></body></html>
"""
OUT.mkdir(parents=True, exist_ok=True)
(OUT / "cases.html").write_text(page)
print(OUT / "cases.html")
