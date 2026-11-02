"""规则初筛：短句与长文共用；只是初筛，结论以人工复核为准"""
import re

# 分行且每行带序号才算列表；「第一，」「一是」开头的分行也算，只是编号风格不同
LIST_LINE = re.compile(r"^\s*(\d+[.、)）]|[-*•]|[（(]\d+[)）]|第[一二三四五六七八九十]+[，、.：:]|[一二三四五六七八九十]是)\s*\S", re.M)
PREAMBLE = ("好的", "整理后", "以下是", "原文", "输出：")
# 擅自加的 Markdown 标题、加粗，以及「一、」开头的小标题行
MARKUP = re.compile(r"\*\*|^\s*#|^\s*[一二三四五六七八九十]+、", re.M)


def is_list(text):
    return len(LIST_LINE.findall(text)) >= 2


def check_terms(case, text):
    fails = []
    for need in case["must"]:
        alts = need if isinstance(need, list) else [need]
        if not any(a in text for a in alts):
            fails.append(f"缺少 {alts[0]}")
    fails += [f"残留 {w}" for w in case.get("must_not", []) if w in text]
    return fails


def check(case, text):
    fails = check_terms(case, text)
    want_list = case.get("list", case["category"] == "list")
    if want_list and not is_list(text):
        fails.append("未成列表")
    if not want_list and is_list(text):
        fails.append("误成列表")
    if text.startswith(PREAMBLE):
        fails.append("多余前缀")
    return fails


def paragraphs(text):
    return [p for p in re.split(r"\n\s*\n", text.strip()) if p.strip()]


def check_long(case, source, text):
    fails = check_terms(case, text)
    if text.startswith(PREAMBLE):
        fails.append("多余前缀")
    if case["list"] and not is_list(text):
        fails.append("未成列表")
    if MARKUP.search(text):
        fails.append("擅加标题或加粗")
    ratio = len(re.sub(r"\s", "", text)) / len(source)
    lo, hi = case["ratio"]
    if not lo <= ratio <= hi:
        fails.append(f"字数比 {ratio:.2f}")
    n = len(paragraphs(text))
    lo, hi = case["paragraphs"]
    if not lo <= n <= hi:
        fails.append(f"段落数 {n}")
    return fails, round(ratio, 2), n
