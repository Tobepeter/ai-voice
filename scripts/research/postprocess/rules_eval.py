"""规则层测试：跑 configs/postprocess/rules-cases.yaml 的全部用例，和期望逐字比较；从项目根运行

用法：.venv/bin/python scripts/research/postprocess/rules_eval.py
每条用例按 rules.yaml 的默认配置把全部规则一起套用（用例里的 config 覆盖默认配置的对应部分）
有失败时逐条打印并退出码为 1。左右对照在看板「口语整理」页（scripts/showcase/export.py 调 evaluate()）
"""
import copy
import difflib
import re
import sys
from pathlib import Path

import yaml

sys.path.insert(0, str(Path(__file__).parent))
import rules
from materials import CONF


def merged(base, override):
    out = copy.deepcopy(base)
    for k, v in (override or {}).items():
        out[k] = {**out.get(k, {}), **v} if isinstance(v, dict) and isinstance(out.get(k), dict) else v
    return out


def tokens(text):
    return re.findall(r"[A-Za-z0-9_.:\-]+|\s+|.", text, re.S)


def diff(before, after):
    """[原文片段, 改成的片段, 是否改动]，看板按这个标红标绿"""
    a, b = tokens(before), tokens(after)
    runs = []
    for op, i1, i2, j1, j2 in difflib.SequenceMatcher(None, a, b, autojunk=False).get_opcodes():
        changed = op != "equal"
        runs.append(["".join(a[i1:i2]), "".join(b[j1:j2]) if changed else "", int(changed)])
    return runs


def evaluate():
    """每组用例的原文、处理后、期望、是否通过、用到了哪些规则"""
    base = rules.load_config()
    groups = yaml.safe_load((CONF / "rules-cases.yaml").read_text())["groups"]
    result = []
    for g in groups:
        cases = []
        for case in g["cases"]:
            out, changed = rules.apply(case["input"], case.get("words", []), merged(base, case.get("config")))
            cases.append(dict(input=case["input"], output=out, expect=case["expect"], ok=out == case["expect"],
                              rules=[rules.GROUPS[n][0] for n in changed], words=case.get("words", []),
                              config=case.get("config") or {}, note=case.get("note", ""), runs=diff(case["input"], out)))
        result.append(dict(key=g["key"], name=g["name"], cases=cases))
    return result


def main():
    groups = evaluate()
    total = sum(len(g["cases"]) for g in groups)
    passed = 0
    for g in groups:
        for case in g["cases"]:
            passed += case["ok"]
            if not case["ok"]:
                print(f"✗ {g['key']} | {case['input']!r} → {case['output']!r}，期望 {case['expect']!r}")
    print(f"{passed}/{total} 条通过")
    sys.exit(0 if passed == total else 1)


if __name__ == "__main__":
    main()
