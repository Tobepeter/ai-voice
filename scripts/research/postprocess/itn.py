"""口述数字写成阿拉伯数字（ITN）：只转确定的，有歧义的原样保留

做法参考听写类工具的经验：自己写规则加保护名单，不用 FST 库。保护名单一部分取自 WeTextProcessing 的
itn/chinese/data/default/whitelist.tsv（Apache-2.0），其余自己补
- 小数：零点三 → 0.3，一点三七米 → 1.37米，六点四二万 → 6.42万；「零点零点一」这种两个「点」的不转，可能是改口
- 百分数、千分数：百分之二十三 → 23%，百分之零点四 → 0.4%，千分之三 → 3‰；「百分之百」不动
- 整数：至少 min（默认 10）才转，三千五百 → 3500，三千五 → 3500，三百一十五万 → 315万，负三十 → -30；
  一到九保留汉字（三个人、第一）
- 号码串：三个以上连着念的单个数字，一五八七三六九零 → 15873690，幺按 1
- 日期：二零二六年十一月三号 → 2026年11月3号；月要和日一起出现，或者前面有年、后面跟着份 / 底 / 初 / 上中下旬，
  「三号线」「阳春三月」不动
- 时间：三点十五分 → 3:15，十三点十分三十六秒 → 13:10:36，三点半 → 3点半，下午三点 → 下午3点，早上一点零二 → 早上1:02；
  单说「三点开会」不动
- 不转：概数（三四个、七八十、十几个、几十、上百、两三百）、分数（默认）、成语和固定说法、「十分认真」
"""
import re

DIGITS = {"零": 0, "〇": 0, "幺": 1, "一": 1, "二": 2, "两": 2, "三": 3, "四": 4, "五": 5, "六": 6, "七": 7, "八": 8, "九": 9}
UNITS = {"十": 10, "百": 100, "千": 1000}
BIG = {"亿": 10 ** 8, "万": 10 ** 4}
N = "零〇幺一二两三四五六七八九十百千万亿"
RUN = rf"[{N}]+(?:点[{N}]+)*"
TIME_WORDS = "上午|下午|中午|晚上|早上|凌晨|傍晚|夜里|半夜|早晨|今天|明天|昨天|后天|今晚|明早|明晚|每天"
MONTH_TAIL = "份|底|初|中旬|上旬|下旬"
# 量词和单位：单说一个「十」时，后面得是这些才转（十个、十年；十拿九稳、合十不转）
MEASURE = set("个人年月日天号岁次件条张本只块元角分秒周倍度米斤克吨页位名家所间层楼台辆架首篇部集期届轮场遍回趟口份座栋套"
              "双对排行列章节项支根片颗粒杯瓶碗盒箱包袋寸尺里亩代级种类样批组队万亿公毫厘千平立摄美英欧港澳韩泰卢镑兆")
# 千克、千米这类：千是单位的一部分
KILO = "克米瓦卡伏赫帕焦"
# 三个连着念的数字后面跟着这些才当号码（三零二房间、幺二零号）；四个以上直接当号码
SEQ_TAIL = set("号房室路栋楼层次元块分秒届期班线")
NOT_MINUS = "胜抱欺自担背辜不正"  # 胜负、抱负、欺负……这些「负」不是负号
# 成语、地名、固定说法：整段原样保留，长的先匹配
PROTECT = [
    # WeTextProcessing whitelist
    "三七二十一", "一年一度", "一点一滴", "三心二意", "阳春三月", "七嘴八舌", "四分五裂", "七荤八素", "三纲五常", "三姑六婆",
    "四大皆空", "五体投地", "六神无主", "七窍生烟", "七擒七纵", "八仙过海", "十恶不赦", "一言九鼎", "一应俱全", "一窍不通",
    "一盘散沙", "十全十美", "一五一十", "让你三分", "乱七八糟", "一日三餐", "十万八千里", "二维码", "十二五", "十三五", "十四五",
    "七乘二十四", "九寨沟", "五台山", "六盘水", "二连浩特", "十堰", "五常",
    # 自己补的
    "十有八九", "十之八九", "略知一二", "三十而立", "四十不惑", "三十六计", "七十二变", "九九八十一", "百分之百", "百分百",
    "五十步笑百步", "三百六十行", "八九不离十", "十万火急", "千千万万", "成千上万", "千方百计", "百发百中", "百战百胜",
    "千军万马", "万无一失", "千载难逢", "九死一生", "千篇一律", "一石二鸟", "三番五次", "七上八下", "七七八八", "乱七八遭",
    "千变万化", "万众一心", "百里挑一", "十字", "十足", "十二分", "十一假期", "十一长假", "十一黄金周", "万万", "亿万",
    "一点一点", "一点点", "十二指肠", "十三陵", "二十四史", "二十四节气", "十一五", "十八罗汉", "十二生肖", "十二星座", "十八般", "一千零一夜",
    "三十六计", "四书五经", "七零八落", "七零八碎", "五零二落", "五零四散", "二万五千里", "十年寒窗", "十年树木", "百年树人",
]


def section(s):
    """万以下的一段：三千五百、三千五（= 3500）、一百零五、十二；结构不对返回 None"""
    if s.startswith("十"):
        s = "一" + s
    total, pending, last, zero = 0, None, None, False
    for i, ch in enumerate(s):
        if ch in DIGITS:
            if pending is not None:
                return None  # 两个数字挨着：三四、七八十，是概数
            if ch == "两" and s[i + 1:i + 2] not in ("百", "千"):
                return None  # 十两、三十两：两是单位
            if DIGITS[ch] == 0:
                zero = True
            else:
                pending = DIGITS[ch]
        elif ch in UNITS:
            if pending is None and ch == "十" and zero:
                pending = 1  # 两千零十 = 2010
            if pending is None or (last and UNITS[ch] >= last):
                return None
            total, pending, last, zero = total + pending * UNITS[ch], None, UNITS[ch], False
        else:
            return None
    if pending is not None:
        # 三千五：省掉的位数按上一档的下一档算；前面有「零」时就是个位（一百零五）
        total += pending if zero or last is None else pending * last // 10
    return total


def cardinal(s):
    """整数，支持万、亿；不认识的结构返回 None"""
    if not s:
        return None
    for name, value in BIG.items():
        if name in s:
            high, _, low = s.partition(name)
            h = 2 if high == "两" else cardinal(high)
            if not h:
                return None  # 万一、千万：前面没有数
            if len(low) == 1 and low in DIGITS and DIGITS[low] and low != "两":
                return h * value + DIGITS[low] * value // 10  # 两万三 = 23000
            rest = low.lstrip("零〇")
            if low and not rest:
                return None
            lo = cardinal(rest) if rest else 0
            return None if lo is None else h * value + lo
    return section(s)


def digits(s):
    return "".join(str(DIGITS[c]) for c in s) if s and all(c in DIGITS and c != "两" for c in s) else None


def integer(s):
    """以万、亿结尾、后面没有零头的保留单位：三百一十五万 → 315万，三亿五千万 → 3亿5000万；带亿的保留亿：一亿两千三百 → 1亿2300"""
    if "亿" in s[:-1] and not s.endswith("万"):
        high, _, low = s.partition("亿")
        h, lo = cardinal(high), cardinal(low.lstrip("零〇")) if low.lstrip("零〇") else None
        return f"{h}亿{lo}" if h and lo else None
    if s[-1] in BIG:
        if "亿" in s[:-1] and s.endswith("万"):
            high, _, low = s.partition("亿")
            h, lo = cardinal(high), integer(low.lstrip("零〇")) if low.lstrip("零〇") else None
            return f"{h}亿{lo}" if h and lo else None
        v = 2 if s[:-1] == "两" else cardinal(s[:-1])
        return f"{v}{s[-1]}" if v else None
    v = cardinal(s)
    return None if v is None else str(v)


def decimal(s):
    """零点三、十二点五、六点四二万；小数部分只能是单个数字连着念"""
    if s.count("点") != 1:
        return None
    left, right = s.split("点")
    unit = right[-1] if right[-1:] in BIG else ""
    whole = 2 if left == "两" else cardinal(left)
    frac = digits(right[:-1] if unit else right)
    return None if whole is None or not frac else f"{whole}.{frac}{unit}"


def clock(hour, minute=None, second=None):
    """时、分、秒都要在范围里；分可以带零（零二）"""
    h = 2 if hour == "两" else cardinal(hour)
    m = None if minute is None else cardinal(minute)
    s = None if second is None else cardinal(second)
    if h is None or h > 24 or (minute is not None and (m is None or m > 59)) or (second is not None and (s is None or s > 59)):
        return None
    out = str(h) if minute is None else f"{h}:{m:02d}"
    return out if second is None else f"{out}:{s:02d}"


def convert(text, min_value=10, fraction=False, protect=()):
    saved = []

    def hide(value):
        saved.append(value)
        return f"{len(saved) - 1}"

    def sub(pattern, fn):
        nonlocal text
        text = re.sub(pattern, fn, text)

    def held(prev, suffix):
        """前面紧挨着的占位符是不是以 suffix 结尾（比如已经转好的年份）"""
        m = re.search("(\\d+)$", prev)
        return bool(m) and saved[int(m.group(1))].endswith(suffix)

    words = sorted({*PROTECT, *protect}, key=len, reverse=True)
    sub("|".join(map(re.escape, words)), lambda m: hide(m.group(0)))

    # 百分数、千分数
    def percent(m):
        value = decimal(m.group(2)) or integer(m.group(2))
        return hide(value + ("%" if m.group(1) == "百" else "‰")) if value else m.group(0)
    sub(rf"([百千])分之({RUN})(?![几多来余{N}])", percent)

    # 分数：默认不转，整段保护起来
    def frac(m):
        a, b = integer(m.group(1)), integer(m.group(2))
        return hide(f"{b}/{a}" if fraction and a and b else m.group(0))
    sub(rf"({RUN})分之({RUN})", frac)

    # 年：二零二六年、零八年、两千零二十六年
    def year(m):
        s = m.group(1)
        value = digits(s) if len(s) == 4 or (len(s) == 2 and s[0] in "零〇") else None
        if value is None and (cardinal(s) or 0) >= 1000:
            value = str(cardinal(s))
        return hide(f"{value}年") if value else m.group(0)
    sub(rf"(?<![{N}])([{N}]{{2,6}})年", year)

    # 月、日
    def month(m):
        mon, day = cardinal(m.group(1)), m.group(2)
        if mon is None or not 1 <= mon <= 12:
            return m.group(0)
        if day:
            d = cardinal(day)
            return hide(f"{mon}月{d}{m.group(3)}") if d and d <= 31 else m.group(0)
        after_year = held(m.string[:m.start()], "年")
        follows = re.match(MONTH_TAIL, m.string[m.end():])
        return hide(f"{mon}月") if after_year or follows else m.group(0)
    sub(rf"(?<![{N}])([{N}]{{1,3}})月(?:([{N}]{{1,3}})([日号]|(?![{N}点分])))?", month)

    # 时间
    def hms(m):
        value = clock(m.group(1), m.group(2), m.group(3))
        return hide(value) if value else m.group(0)
    sub(rf"(?<![{N}])([{N}]{{1,3}})点([{N}]{{1,3}})分(?:([{N}]{{1,3}})秒)?", hms)

    def half(m):
        value = clock(m.group(1))
        return hide(f"{value}点") + m.group(2) if value else m.group(0)
    sub(rf"(?<![{N}])([{N}]{{1,3}})点([半钟整])", half)

    def after_word(m):
        value = clock(m.group(2), m.group(3)) if m.group(3) else clock(m.group(2))
        if not value:
            return m.group(0)
        return m.group(1) + hide(value if m.group(3) else f"{value}点")
    sub(rf"((?:{TIME_WORDS})的?)([{N}]{{1,3}})点([{N}]{{1,3}})?(?![{N}点分])", after_word)

    # 剩下的数字
    def run(m):
        sign, s = m.group(1) or "", m.group(2)
        before, after = m.string[max(0, m.start() - 1):m.start()], m.string[m.end():m.end() + 2]
        keep = m.group(0)
        if before in ("几", "数", "上", "成", "好") and s[0] in "十百千万亿" or after[:1] in ("几", "来") and s[-1] in "十百千万亿":
            return keep  # 概数：几十、上百、十几、十来个
        if after[:1] == "大" and "点" not in s:
            return keep  # 十大、二十大
        if "点" in s and after[:1] == "点":
            return keep  # 一点一点
        if "点" in s:
            if s.count("点") > 1:
                return keep  # 零点零点一：可能是改口，不猜
            value = decimal(s)
            if value is None and "十" in s.split("点")[1]:
                value = clock(*s.split("点"))  # 三点十五 → 3:15
        elif (seq := digits(s)) and (len(s) >= 4 or len(s) == 3 and (after[:1] in SEQ_TAIL or "幺" in s)):
            value = seq
        elif s == "十" and (after[:1] not in MEASURE | {"多", "余"} or after[:1] == "分" and after[1:2] not in ("钟", "之", "")
                           and re.match(r"[一-鿿]", after[1:2])):
            return keep  # 单说一个「十」后面不是量词：十拿九稳、合十、十分认真
        else:
            v, tail = cardinal(s), ""
            if v is None and s.endswith("千") and after[:1] in KILO:
                v, s, tail = cardinal(s[:-1]), s[:-1], "千"  # 二十五千克
            elif (v is None and len(s) > 2 and s[-1] in DIGITS and after[:1] in MEASURE
                  and not (s[-2] in DIGITS and DIGITS[s[-1]] == DIGITS[s[-2]] + 1)):
                v, s, tail = cardinal(s[:-1]), s[:-1], s[-1]  # 一万五一个月：最后的「一」属于后面的「一个月」；四十五六度是概数
            value = integer(s) + tail if v is not None and v >= min_value else None
        if not value:
            return keep
        if sign and (m.start() == 0 or m.string[m.start() - 1] not in NOT_MINUS):
            return "-" + value
        return sign + value
    sub(rf"(负)?({RUN})", run)
    return re.sub("(\\d+)", lambda m: saved[int(m.group(1))], text)
