"""规则层：模型整理之后，只处理答案固定、触发条件很窄的格式偏好；不依赖模型，同样输入永远同样输出

配置见 configs/postprocess/rules.yaml（开哪几组、单字母合并的写法、空格方式、叹词、替换表、英文词表）
规则分 4 组，只能整组开关：english（spelled、letters、dictionary）、replace、numbers、format（interjection、particle、punct、exclaim、spacing、period）
- spelled：「Claude，C L A U D E」这种先说一遍再逐个字母拼读，合并成一个词
- letters：连着念的单个字母被拆开（H T M L），至少 min 个才合并，按词表写法，否则按 case 统一大小写
- dictionary：词表里的英文词统一成词表写法，不区分大小写，也认拆开的字母；词表里没有的不动
- replace：替换表。每条可以写几种错写指向同一个结果，换成空就是删掉；长的先匹配；可以限定只在句首、句尾或整句只有这个词时替换；
  英文按整词、不区分大小写匹配，输出按配置里写的大小写；网址、邮箱、反引号里的代码不替换
- interjection：句首「叹词 + 逗号」去掉；「啊？」这种单独成句的不动
- particle：句尾的「啊」换成「呀」；「啦」是「了 + 啊」，意思不同，不自动换
- punct：重复标点合并、中文之间的半角标点改全角、中文标点前的空格去掉、行首多余的逗号去掉
- exclaim：感叹号语气太冲，句中的改成逗号，段尾的去掉；问号前、逗号前的直接删
- spacing：中英文之间加空格（add）、去掉空格（remove）或不动（keep）；数字不加
- numbers：口述数字写成阿拉伯数字（小数、百分数、十以上的整数、号码、日期、时间），概数、成语、有歧义的不动，规则见 itn.py
- period：去掉段尾的句号
"""
import os
import re
from pathlib import Path

import yaml

import itn

CJK = r"一-鿿"
LETTER_GAP = r"[\s\-·.]*"
SPELL_GAP = r"[\s\-·.,，、]+"
CONFIG = Path(os.environ["POSTPROCESS_CONF"]) / "rules.yaml" if "POSTPROCESS_CONF" in os.environ else \
    Path(__file__).resolve().parents[3] / "configs/postprocess/rules.yaml"
RULES = {"spelled": "单词加拼读合并", "letters": "单个字母连写", "dictionary": "按词表统一写法", "replace": "原词换成指定写法或删掉",
         "numbers": "数字写成阿拉伯数字", "interjection": "句首叹词", "particle": "句尾啊改呀", "punct": "标点规范", "exclaim": "感叹号改逗号",
         "spacing": "中英文空格", "period": "去段尾句号"}
# 对外只按组开关，组内规则按 RULES 的顺序执行
GROUPS = {"english": ("英文写法", ["spelled", "letters", "dictionary"]),
          "replace": ("替换表", ["replace"]),
          "numbers": ("数字", ["numbers"]),
          "format": ("格式", ["interjection", "particle", "punct", "exclaim", "spacing", "period"])}
GROUP_OF = {rule: group for group, (_, members) in GROUPS.items() for rule in members}
# 网址、邮箱、反引号里的代码不参与替换
PROTECT = re.compile(r"https?://\S+|[\w.+-]+@[\w-]+(?:\.[\w-]+)+|`[^`\n]*`")
SENTENCE_END = r"[。！？!?]"


def load_config(path=CONFIG):
    return yaml.safe_load(Path(path).read_text())


def _letters(word):
    """词表词的各种写法：原样、全大写、字母之间有空格或短横线"""
    return LETTER_GAP.join(re.escape(ch) for ch in word)


def spelled(text):
    def merge(m):
        word, spelling = m.group(1), m.group(2)
        return word if re.sub(r"[^A-Za-z]", "", spelling).lower() == word.lower() else m.group(0)
    return re.sub(rf"(?<![A-Za-z])([A-Za-z]{{2,}})[，,、\s]*([A-Za-z](?:{LETTER_GAP}[A-Za-z])+)(?![A-Za-z])", merge, text)


def letters(text, words=(), min_count=3, case="lower"):
    known = {w.lower(): w for w in words}

    def join(m):
        word = re.sub(r"[^A-Za-z]", "", m.group(0))
        if word.lower() in known:
            return known[word.lower()]
        return {"lower": word.lower(), "upper": word.upper()}.get(case, word)
    return re.sub(rf"(?<![A-Za-z])[A-Za-z](?:{SPELL_GAP}[A-Za-z]){{{min_count - 1},}}(?![A-Za-z])", join, text)


def dictionary(text, words):
    for word in sorted({w.strip() for w in words if w.strip()}, key=len, reverse=True):
        if re.fullmatch(r"[A-Za-z]{2,}", word):
            pattern = rf"(?<![A-Za-z]){_letters(word)}(?![A-Za-z])"
        else:
            pattern = rf"(?<![A-Za-z]){re.escape(word)}(?![A-Za-z])"
        text = re.sub(pattern, word, text, flags=re.I)
    return text


def _outside(text, fn):
    """只对保护区以外的部分执行 fn"""
    parts, last = [], 0
    for m in PROTECT.finditer(text):
        parts += [fn(text[last:m.start()]), m.group(0)]
        last = m.end()
    return "".join(parts + [fn(text[last:])])


def _entries(table):
    """替换表的两种写法：{原词: 替换} 或 [{from: 原词或列表, to: 替换, where: 位置}]，展开后长的在前"""
    items = table.items() if isinstance(table, dict) else ((e["from"], e["to"], e.get("where", "anywhere")) for e in table or [])
    flat = []
    for item in items:
        sources, target, where = (*item, "anywhere") if len(item) == 2 else item
        for source in [sources] if isinstance(sources, str) else sources:
            flat.append((source, target, where))
    return sorted(flat, key=lambda e: len(e[0]), reverse=True)


def _sub(text, source, target, where):
    english = re.fullmatch(r"[A-Za-z][A-Za-z .'-]*", source)
    core = rf"(?<![A-Za-z]){re.escape(source)}(?![A-Za-z])" if english else re.escape(source)
    pattern = {
        "anywhere": core,
        "start": rf"(?:^|(?<={SENTENCE_END}))\s*{core}",
        "end": rf"{core}(?={SENTENCE_END}?\s*(?:\n|$))",
        "whole": rf"^\s*{core}(?={SENTENCE_END}?\s*$)",
    }[where]
    return re.sub(pattern, lambda m: target, text, flags=re.I if english else 0)


def replace(text, table):
    for source, target, where in _entries(table):
        text = _outside(text, lambda part: _sub(part, source, target, where)) if where != "whole" else _sub(text, source, target, where)
    return text


def interjection(text, words):
    if not words:
        return text
    alts = "|".join(map(re.escape, words))
    return re.sub(rf"(?:^|(?<=[。！？!?\n]))\s*(?:{alts})[，,]\s*", "", text)


def particle(text):
    return re.sub(rf"(?<=[{CJK}])啊(?=[，。！？,.!?；;、\s]|$)", "呀", text)


def punct(text):
    full = {",": "，", "?": "？", "!": "！", ";": "；", ":": "："}
    text = re.sub(rf"(?<=[{CJK}])\s*([,?!;:])(?=\s*[{CJK}]|\s*$)", lambda m: full[m.group(1)], text)
    text = re.sub(rf"(?<=[{CJK}])\.(?=\s*[{CJK}]|\s*$)", "。", text)
    text = re.sub(r"\s+(?=[，。！？、；：）」』”])", "", text)
    text = re.sub(r"([，。！？、；：])\1+", r"\1", text)
    text = re.sub(r"[，、；：]+(?=[。！？])", "", text)
    return re.sub(r"(?m)^[，、；：。]+", "", text)


def exclaim(text):
    text = re.sub(r"！+(?=[，。？、；：])", "", text)
    text = re.sub(r"！+(?=\s*(?:\n|$))", "。", text)
    return re.sub(r"！+", "，", text)


def spacing(text, mode="add"):
    if mode == "add":
        return re.sub(rf"(?<=[{CJK}])(?=[A-Za-z])|(?<=[A-Za-z])(?=[{CJK}])|(?<=[A-Za-z][0-9])(?=[{CJK}])", " ", text)
    if mode == "remove":
        return re.sub(rf"(?<=[{CJK}]) +(?=[A-Za-z0-9])|(?<=[A-Za-z0-9]) +(?=[{CJK}])", "", text)
    return text


def period(text):
    return re.sub(r"。(?=\n|$)", "", text)


def apply(text, words=(), config=None):
    """按固定顺序执行配置里开启的组，返回结果和实际改动了文字的组名；words 会并进配置里的词表"""
    config = config or load_config()
    words = list(dict.fromkeys([*(config.get("words") or []), *words]))
    letter_cfg = config.get("letters") or {}
    number_cfg = config.get("numbers") or {}
    steps = {
        "spelled": lambda t: spelled(t),
        "letters": lambda t: letters(t, words, letter_cfg.get("min", 3), letter_cfg.get("case", "lower")),
        "dictionary": lambda t: dictionary(t, words),
        "replace": lambda t: replace(t, config.get("replace")),
        "interjection": lambda t: interjection(t, config.get("interjection")),
        "particle": particle,
        "punct": punct,
        "exclaim": exclaim,
        "spacing": lambda t: spacing(t, config.get("spacing", "add")),
        "numbers": lambda t: _outside(t, lambda part: itn.convert(part, number_cfg.get("min", 10), number_cfg.get("fraction", False),
                                                                number_cfg.get("protect") or [])),
        "period": period,
    }
    changed = []
    for name in RULES:
        group = GROUP_OF[name]
        if group not in config.get("enabled", []):
            continue
        new = steps[name](text)
        if new != text and group not in changed:
            changed.append(group)
        text = new
    return text, changed
