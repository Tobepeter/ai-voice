"""规则层：模型整理之后，只处理答案固定、触发条件很窄的格式偏好；不依赖模型，同样输入永远同样输出

配置见 configs/postprocess/rules.yaml（开哪些规则、单字母合并的写法、空格方式、叹词、替换表、英文词表）
- spelled：「Claude，C L A U D E」这种先说一遍再逐个字母拼读，合并成一个词
- letters：连着念的单个字母被拆开（H T M L），至少 min 个才合并，按词表写法，否则按 case 统一大小写
- dictionary：词表里的英文词统一成词表写法，不区分大小写，也认拆开的字母；词表里没有的不动
- replace：替换表，原词换成指定写法，换成空就是删掉；英文按整词匹配
- interjection：句首「叹词 + 逗号」去掉；「啊？」这种单独成句的不动
- particle：句尾的「啊」换成「呀」；「啦」是「了 + 啊」，意思不同，不自动换
- punct：重复标点合并、中文之间的半角标点改全角、中文标点前的空格去掉、行首多余的逗号去掉
- spacing：中英文之间加空格（add）、去掉空格（remove）或不动（keep）；数字不加
- period：去掉段尾的句号
"""
import re
from pathlib import Path

import yaml

CJK = r"一-鿿"
LETTER_GAP = r"[\s\-·.]*"
SPELL_GAP = r"[\s\-·.,，、]+"
CONFIG = Path(__file__).resolve().parents[3] / "configs/postprocess/rules.yaml"
RULES = {"spelled": "单词加拼读合并", "letters": "单个字母连写", "dictionary": "按词表统一写法", "replace": "替换表",
         "interjection": "句首叹词", "particle": "句尾啊改呀", "punct": "标点规范", "spacing": "中英文空格",
         "period": "去段尾句号"}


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


def replace(text, table):
    for old, new in (table or {}).items():
        if re.fullmatch(r"[A-Za-z][A-Za-z ]*", old):
            text = re.sub(rf"(?<![A-Za-z]){re.escape(old)}(?![A-Za-z])", new, text, flags=re.I)
        else:
            text = text.replace(old, new)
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


def spacing(text, mode="add"):
    if mode == "add":
        return re.sub(rf"(?<=[{CJK}])(?=[A-Za-z])|(?<=[A-Za-z])(?=[{CJK}])|(?<=[A-Za-z][0-9])(?=[{CJK}])", " ", text)
    if mode == "remove":
        return re.sub(rf"(?<=[{CJK}]) +(?=[A-Za-z0-9])|(?<=[A-Za-z0-9]) +(?=[{CJK}])", "", text)
    return text


def period(text):
    return re.sub(r"。(?=\n|$)", "", text)


def apply(text, words=(), config=None):
    """按固定顺序执行配置里开启的规则，返回结果和实际改动了文字的规则名；words 会并进配置里的词表"""
    config = config or load_config()
    words = list(dict.fromkeys([*(config.get("words") or []), *words]))
    letter_cfg = config.get("letters") or {}
    steps = {
        "spelled": lambda t: spelled(t),
        "letters": lambda t: letters(t, words, letter_cfg.get("min", 3), letter_cfg.get("case", "lower")),
        "dictionary": lambda t: dictionary(t, words),
        "replace": lambda t: replace(t, config.get("replace")),
        "interjection": lambda t: interjection(t, config.get("interjection")),
        "particle": particle,
        "punct": punct,
        "spacing": lambda t: spacing(t, config.get("spacing", "add")),
        "period": period,
    }
    changed = []
    for name in RULES:
        if name not in config.get("enabled", []):
            continue
        new = steps[name](text)
        if new != text:
            changed.append(name)
        text = new
    return text, changed
