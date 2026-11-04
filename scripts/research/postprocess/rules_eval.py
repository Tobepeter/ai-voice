"""规则层测试：跑 configs/postprocess/rules-cases.yaml 的全部用例，生成左右对照的 HTML；从项目根运行

用法：.venv/bin/python scripts/research/postprocess/rules_eval.py
每条用例按 rules.yaml 的默认配置把全部规则一起套用（用例里的 config 覆盖默认配置的对应部分），和期望逐字比较
输出 data/outputs/postprocess/rules.html（Git 不包含），有失败时退出码为 1
"""
import copy
import difflib
import html
import re
import sys
from pathlib import Path

import yaml

sys.path.insert(0, str(Path(__file__).parent))
import rules
from materials import CONF, OUT

esc = html.escape


def merged(base, override):
    out = copy.deepcopy(base)
    for k, v in (override or {}).items():
        out[k] = {**out.get(k, {}), **v} if isinstance(v, dict) and isinstance(out.get(k), dict) else v
    return out


def tokens(text):
    return re.findall(r"[A-Za-z0-9_.:\-]+|\s+|.", text, re.S)


def diff_html(before, after):
    a, b = tokens(before), tokens(after)
    out = []
    for op, i1, i2, j1, j2 in difflib.SequenceMatcher(None, a, b, autojunk=False).get_opcodes():
        if op == "equal":
            out.append(esc("".join(b[j1:j2])))
            continue
        if i2 > i1:
            out.append(f'<del>{esc("".join(a[i1:i2]))}</del>')
        if j2 > j1:
            out.append(f'<ins>{esc("".join(b[j1:j2]))}</ins>')
    return "".join(out).replace("\n", "<br>")


def main():
    base = rules.load_config()
    groups = yaml.safe_load((CONF / "rules-cases.yaml").read_text())["groups"]
    total = passed = 0
    sections, nav = [], []
    for g in groups:
        rows, ok_count = [], 0
        for case in g["cases"]:
            out, changed = rules.apply(case["input"], case.get("words", []), merged(base, case.get("config")))
            ok = out == case["expect"]
            ok_count += ok
            extra = " · ".join(x for x in [
                ("词表：" + "、".join(case["words"])) if case.get("words") else "",
                ("配置：" + "，".join(f"{k}={v}" for k, v in case["config"].items())) if case.get("config") else "",
                case.get("note", ""),
            ] if x)
            rules_used = "、".join(rules.GROUPS[n][0] for n in changed) or "没有改动"
            expect = "" if ok else f'<div class="expect">期望：{esc(case["expect"]).replace(chr(10), "<br>")}</div>'
            rows.append(f"""<tr class="{'ok' if ok else 'bad'}">
<td class="mark">{'✓' if ok else '✗'}</td>
<td>{esc(case['input']).replace(chr(10), '<br>')}{f'<div class="meta">{esc(extra)}</div>' if extra else ''}</td>
<td>{diff_html(case['input'], out)}{expect}<div class="meta">{esc(rules_used)}</div></td>
</tr>""")
            if not ok:
                print(f"✗ {g['key']} | {case['input']!r} → {out!r}，期望 {case['expect']!r}")
        total += len(g["cases"])
        passed += ok_count
        nav.append(f'<a href="#{g["key"]}">{esc(g["name"])} {ok_count}/{len(g["cases"])}</a>')
        sections.append(f"""<section id="{g['key']}"><h2>{esc(g['name'])}<span class="count">{ok_count}/{len(g['cases'])} 通过</span></h2>
<table><thead><tr><th></th><th>原文</th><th>规则处理后（红色删掉，绿色新增）</th></tr></thead><tbody>{''.join(rows)}</tbody></table></section>""")
    page = f"""<!doctype html>
<html lang="zh-CN"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>规则层对照</title>
<style>
:root {{ --bg:#f7f7f5; --card:#fff; --text:#1f2328; --muted:#6b7280; --line:#e5e7eb; --del:#fecaca; --ins:#bbf7d0; --ok:#047857; --bad:#b91c1c; --bad-bg:#fef2f2; }}
@media (prefers-color-scheme: dark) {{ :root {{ --bg:#16181d; --card:#1e2128; --text:#e6e6e6; --muted:#9ca3af; --line:#2f333b; --del:#7f1d1d; --ins:#14532d; --ok:#6ee7b7; --bad:#fca5a5; --bad-bg:#2a1515; }} }}
* {{ box-sizing:border-box; }}
body {{ margin:0; background:var(--bg); color:var(--text); font:15px/1.7 -apple-system, "PingFang SC", "Helvetica Neue", sans-serif; }}
main {{ max-width:1100px; margin:0 auto; padding:32px 16px 64px; }}
h1 {{ font-size:24px; margin:0 0 4px; }}
.sub {{ color:var(--muted); margin:0 0 20px; }}
nav {{ display:flex; flex-wrap:wrap; gap:8px; margin-bottom:24px; }}
nav a {{ color:var(--text); text-decoration:none; border:1px solid var(--line); background:var(--card); border-radius:999px; padding:4px 12px; font-size:13px; }}
section {{ background:var(--card); border:1px solid var(--line); border-radius:12px; padding:16px 20px; margin-bottom:20px; overflow-x:auto; }}
h2 {{ font-size:17px; margin:0 0 10px; display:flex; align-items:baseline; gap:10px; }}
.count {{ color:var(--muted); font-size:13px; font-weight:normal; }}
table {{ width:100%; border-collapse:collapse; }}
th {{ text-align:left; color:var(--muted); font-weight:500; font-size:13px; border-bottom:1px solid var(--line); padding:6px 8px; }}
td {{ border-bottom:1px solid var(--line); padding:8px; vertical-align:top; width:48%; }}
td.mark {{ width:28px; font-weight:600; }}
tr.ok .mark {{ color:var(--ok); }}
tr.bad {{ background:var(--bad-bg); }}
tr.bad .mark {{ color:var(--bad); }}
tr:last-child td {{ border-bottom:none; }}
del {{ background:var(--del); text-decoration:line-through; border-radius:3px; padding:0 2px; }}
ins {{ background:var(--ins); text-decoration:none; border-radius:3px; padding:0 2px; }}
.meta {{ color:var(--muted); font-size:12px; margin-top:4px; }}
.expect {{ color:var(--bad); font-size:13px; margin-top:4px; }}
</style></head><body><main>
<h1>规则层对照</h1>
<p class="sub">{passed}/{total} 条通过 · 默认配置 configs/postprocess/rules.yaml，全部规则一起套用 · 用例 configs/postprocess/rules-cases.yaml</p>
<nav>{''.join(nav)}</nav>
{''.join(sections)}
</main></body></html>
"""
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "rules.html").write_text(page)
    print(f"{passed}/{total} 条通过 · {OUT / 'rules.html'}")
    sys.exit(0 if passed == total else 1)


if __name__ == "__main__":
    main()
