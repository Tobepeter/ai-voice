"""规则层：模型整理之后，只处理答案固定、触发条件很窄的格式偏好；不依赖模型，同样输入永远同样输出

- spelled：「Claude，C L A U D E」这种先说一遍再逐个字母拼读，合并成一个词
- dictionary：用户词典里的词统一成词典写法，不区分大小写，也认拆开的字母（E X A → exa）；词典里没有的不动
- particle：句尾的「啊」换成「呀」；句首叹词「啊，」「啊？」不动，「啦」意思不同，不自动换
- spacing：中文和英文之间加空格；数字不动
- period：去掉段尾的句号
"""
import re

CJK = r"一-鿿"
LETTER_GAP = r"[\s\-·.]*"


def _letters(word):
    """词典词的各种写法：原样、全大写、字母之间有空格或短横线"""
    return LETTER_GAP.join(re.escape(ch) for ch in word)


def spelled(text):
    def merge(m):
        word, spelling = m.group(1), m.group(2)
        return word if re.sub(r"[^A-Za-z]", "", spelling).lower() == word.lower() else m.group(0)
    return re.sub(rf"(?<![A-Za-z])([A-Za-z]{{2,}})[，,、\s]*([A-Za-z](?:{LETTER_GAP}[A-Za-z])+)(?![A-Za-z])", merge, text)


def dictionary(text, words):
    for word in sorted({w.strip() for w in words if w.strip()}, key=len, reverse=True):
        if re.fullmatch(r"[A-Za-z]{2,}", word):
            pattern = rf"(?<![A-Za-z]){_letters(word)}(?![A-Za-z])"
        else:
            pattern = rf"(?<![A-Za-z]){re.escape(word)}(?![A-Za-z])"
        text = re.sub(pattern, word, text, flags=re.I)
    return text


def particle(text):
    return re.sub(rf"(?<=[{CJK}])啊(?=[，。！？,.!?；;、\s]|$)", "呀", text)


def spacing(text):
    return re.sub(rf"(?<=[{CJK}])(?=[A-Za-z])|(?<=[A-Za-z])(?=[{CJK}])|(?<=[A-Za-z][0-9])(?=[{CJK}])", " ", text)


def period(text):
    return re.sub(r"。(?=\n|$)", "", text)


RULES = {"spelled": "单词加拼读合并", "dictionary": "用户词典", "particle": "句尾啊改呀", "spacing": "中英文空格", "period": "去段尾句号"}


def apply(text, words=(), enabled=("spelled", "dictionary", "particle", "spacing")):
    """按固定顺序执行开启的规则，返回结果和实际改动了文字的规则名"""
    changed = []
    for name in RULES:
        if name not in enabled:
            continue
        new = dictionary(text, words) if name == "dictionary" else globals()[name](text)
        if new != text:
            changed.append(name)
        text = new
    return text, changed
