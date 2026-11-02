"""长文切块与分段规则：按句切开，改口和列举不拆开，按话题和列举分段；聊天版和基础模型共用"""
import re

from scoring import LIST_LINE, is_list

SENT_END = re.compile(r"(?<=[。！？!?；;])")
# 以改口词开头的句子并入前一句，保证改口和被改的内容在同一块
REPAIR_START = re.compile(r"^(哦?不对|哦不|不是|我是说|说错了|更正一下|等一下|算了)")
# 列举从「首先 / 第一 / 一是」开始，后续以「然后 / 最后 / 第二 / 二是」等开头的句子并入同一组
ENUM_START = re.compile(r"首先|第一|一是|其一")
ENUM_NEXT = re.compile(r"^(然后|其次|接着|再|最后|第[二三四五六七八九十]|[二三四五六七八九十]是)")
# 一句话里自带两项以上编号，如「第一是身份证，第二是充电宝」
ENUM_INLINE = re.compile(r"第[一二三四五六七八九十]|[一二三四五六七八九十]是")
# 一句话里出现「先 / 首先 / 第一」并且后面还有「然后 / 再 / 最后」，可能是列举，也可能是叙述，拿不准
ENUM_MAYBE = re.compile(r"(先|第一|一是|其一).*(然后|其次|接着|再|最后)")
# 话题转换的起头句另起一块，并且另起一段；没有这类词时靠字数兜底
TOPIC_START = re.compile(r"^(然后呢|然后说一下|然后还有|另外|接下来|还有一个|哦对了|关于|再说一下)")


def split_sentences(text, max_len=80):
    out = []
    for part in (p for p in SENT_END.split(text) if p.strip()):
        while len(part) > max_len and (cut := part.rfind("，", 0, max_len)) > 0:
            out.append(part[:cut + 1])
            part = part[cut + 1:]
        out.append(part)
    return out


def group(sentences):
    """返回 (单元, 是否列举)：改口并入前一句，列举整组并入一个单元；是否列举为 True / False / None（拿不准）"""
    units, in_enum = [], False
    for s in sentences:
        if units and REPAIR_START.match(s):
            units[-1][0] += s
        elif units and in_enum and ENUM_NEXT.match(s):
            units[-1] = [units[-1][0] + s, True]
            in_enum = not s.startswith("最后")
        else:
            units.append([s, True if len(ENUM_INLINE.findall(s)) >= 2 else None if ENUM_MAYBE.search(s) else False])
            in_enum = bool(ENUM_START.search(s))
    return units


def chunk(units, max_chars=120, max_units=3):
    """返回 [{text, list, topic}]；话题起头句另起一块；list 有一个单元确定是列举就是 True，否则有拿不准的就是 None"""
    chunks, cur = [], []
    for u in units:
        if cur and (TOPIC_START.match(u[0]) or len("".join(x[0] for x in cur)) + len(u[0]) > max_chars or len(cur) >= max_units):
            chunks.append(cur)
            cur = []
        cur.append(u)
    chunks += [cur] if cur else []
    return [dict(text="".join(x[0] for x in c), list=_enum([x[1] for x in c]), topic=bool(TOPIC_START.match(c[0][0])))
            for c in chunks]


def _enum(flags):
    return True if True in flags else None if None in flags else False


def join(outputs):
    text = ""
    for out in outputs:
        if text and (is_list(out) or LIST_LINE.search(text.splitlines()[-1])):
            text += "\n"
        text += out
    return text


def paragraph(chunks, outputs, max_chars=150):
    """只在块之间断开：话题起头的块、列举块前面另起一段；一段超过 max_chars 字也另起一段"""
    paras = [[outputs[0]]]
    for c, out in zip(chunks[1:], outputs[1:]):
        if c["topic"] or c["list"] or len("".join(paras[-1])) >= max_chars:
            paras.append([])
        paras[-1].append(out)
    return "\n\n".join(join(p) for p in paras)


def split(text):
    return chunk(group(split_sentences(text)))
