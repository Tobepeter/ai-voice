"""长文整理：整段一次处理，对比切块逐块处理再分段；从项目根运行

用法：.venv/bin/python scripts/research/postprocess/longform.py qwen3.5-4b-4bit
两种方式都用示范对话提示，并复用系统提示词 + 示范的前缀缓存
- whole：整段一次交给模型，作为对照
- chunk：按句切块后逐块处理，块之间不传上下文
  规则判断块里有没有列举，在系统提示词末尾告诉模型要不要排成列表；输出和判断不符时追问一轮重来
  分段也用规则：只在块之间断开，话题起头的块和列举块前面另起一段
两种方式的输出都过一道格式规则：繁体转简体（模型偶尔输出「於」这类字）
"""
import copy
import json
import re
import sys
import time
from pathlib import Path

import mlx.core as mx
from opencc import OpenCC
from mlx_lm import load, stream_generate
from mlx_lm.models.cache import make_prompt_cache
from mlx_lm.sample_utils import make_sampler

sys.path.insert(0, str(Path(__file__).parent))
from materials import OUT, load_long, load_shots, load_system_prompt
from scoring import LIST_LINE, check_long, is_list

SENT_END = re.compile(r"(?<=[。！？!?；;])")
# 以改口词开头的句子并入前一句，保证改口和被改的内容在同一块
REPAIR_START = re.compile(r"^(哦?不对|哦不|不是|我是说|说错了|更正一下|等一下|算了)")
# 列举从「首先 / 第一 / 一是」开始，后续以「然后 / 最后 / 第二 / 二是」等开头的句子并入同一组
ENUM_START = re.compile(r"首先|第一|一是|其一")
ENUM_NEXT = re.compile(r"^(然后|其次|接着|再|最后|第[二三四五六七八九十]|[二三四五六七八九十]是)")
# 一句话里自带两项以上编号，如「第一是身份证，第二是充电宝」
ENUM_INLINE = re.compile(r"第[一二三四五六七八九十]|[一二三四五六七八九十]是")
# 话题转换的起头句另起一块，并且另起一段
TOPIC_START = re.compile(r"^(然后呢|然后说一下|然后还有|另外|接下来|还有一个|哦对了|关于|再说一下)")
LIST_HINT = "8. 这次要整理的这段话里有明确的列举，把列举的各项整理为编号列表，其余部分保持句子形式。"
PROSE_HINT = "8. 这次要整理的这段话里没有明确的列举，全部保持原来的句子形式，不要整理成列表。"
LIST_RETRY = "这段话里有明确的列举，把列举的各项整理为编号列表，重新输出整理后的文字。"
PROSE_RETRY = "不要排成列表，保持原来的句子形式，重新输出整理后的文字。"

name = sys.argv[1]
row = {r["name"]: r for r in json.loads((OUT / "models.json").read_text())}[name]
model, tokenizer = load(row["path"])
sampler = make_sampler(temp=0.0)
t2s = OpenCC("t2s").convert
shots = []
for shot in load_shots():
    shots += [{"role": "user", "content": shot["input"]}, {"role": "assistant", "content": shot["output"]}]


def base(hint=None):
    system = load_system_prompt().rstrip() + ("\n" + hint if hint else "")
    return [{"role": "system", "content": system}] + shots


def encode(messages):
    prompt = tokenizer.apply_chat_template(messages, add_generation_prompt=True, tokenize=False, enable_thinking=False)
    return tokenizer.encode(prompt, add_special_tokens=False)


def build_prefix(hint):
    a, b = encode(base(hint) + [{"role": "user", "content": "甲"}]), encode(base(hint) + [{"role": "user", "content": "乙乙"}])
    n = next(i for i, (x, y) in enumerate(zip(a, b)) if x != y)
    cache = make_prompt_cache(model)
    model(mx.array([a[:n]]), cache=cache)
    mx.eval([c.state for c in cache])
    return a[:n], cache


prefixes = {hint: build_prefix(hint) for hint in (None, LIST_HINT, PROSE_HINT)}


def generate(messages, hint=None):
    ids = encode(messages)
    prefix, prefix_cache = prefixes[hint]
    assert ids[:len(prefix)] == prefix
    ids, cache = ids[len(prefix):], copy.deepcopy(prefix_cache)
    pieces = []
    t0 = time.perf_counter()
    for resp in stream_generate(model, tokenizer, mx.array(ids), max_tokens=2048, sampler=sampler, prompt_cache=cache):
        pieces.append(resp.text)
    return "".join(pieces).strip(), round(time.perf_counter() - t0, 3)


def split_sentences(text, max_len=80):
    out = []
    for part in (p for p in SENT_END.split(text) if p.strip()):
        while len(part) > max_len and (cut := part.rfind("，", 0, max_len)) > 0:
            out.append(part[:cut + 1])
            part = part[cut + 1:]
        out.append(part)
    return out


def group(sentences):
    """返回 (单元, 是否列举)：改口并入前一句，列举整组并入一个单元"""
    units, in_enum = [], False
    for s in sentences:
        if units and REPAIR_START.match(s):
            units[-1][0] += s
        elif units and in_enum and ENUM_NEXT.match(s):
            units[-1] = [units[-1][0] + s, True]
            in_enum = not s.startswith("最后")
        else:
            units.append([s, len(ENUM_INLINE.findall(s)) >= 2])
            in_enum = bool(ENUM_START.search(s))
    return units


def chunk(units, max_chars=120, max_units=3):
    """返回 [{text, list, topic}]；话题起头句另起一块"""
    chunks, cur = [], []
    for u in units:
        if cur and (TOPIC_START.match(u[0]) or len("".join(x[0] for x in cur)) + len(u[0]) > max_chars or len(cur) >= max_units):
            chunks.append(cur)
            cur = []
        cur.append(u)
    chunks += [cur] if cur else []
    return [dict(text="".join(x[0] for x in c), list=any(x[1] for x in c), topic=bool(TOPIC_START.match(c[0][0])))
            for c in chunks]


def join(outputs):
    text = ""
    for out in outputs:
        if text and (is_list(out) or LIST_LINE.search(text.splitlines()[-1])):
            text += "\n"
        text += out
    return text


def process(c):
    """整理一块；规则判断要不要成列表，模型输出不符时追问一轮"""
    hint, retry = (LIST_HINT, LIST_RETRY) if c["list"] else (PROSE_HINT, PROSE_RETRY)
    messages = base(hint) + [{"role": "user", "content": c["text"]}]
    out, sec = generate(messages, hint)
    retried = is_list(out) != c["list"]
    if retried:
        out, sec2 = generate(messages + [{"role": "assistant", "content": out}, {"role": "user", "content": retry}], hint)
        sec = round(sec + sec2, 3)
    # 段落由分段规则决定，块内的空行压成单个换行
    return t2s(re.sub(r"\n\s*\n", "\n", out)), sec, retried


def paragraph(chunks, outputs):
    paras = [[outputs[0]]]
    for c, out in zip(chunks[1:], outputs[1:]):
        if c["topic"] or c["list"]:
            paras.append([])
        paras[-1].append(out)
    return "\n\n".join(join(p) for p in paras)


generate(base() + [{"role": "user", "content": "嗯，那个，我们明天再聊吧"}])
results = []
for case in load_long():
    src = case["input"]
    chunks = chunk(group(split_sentences(src)))
    text, seconds = generate(base() + [{"role": "user", "content": src}])
    runs = {"whole": dict(output=t2s(text), total=seconds, chunk_seconds=[seconds])}
    outs, times, retried = zip(*(process(c) for c in chunks))
    runs["chunk"] = dict(output=paragraph(chunks, outs), chunk_outputs=outs, chunk_seconds=times, retried=retried,
                         total=round(sum(times), 3))
    for mode, r in runs.items():
        r["fails"], r["ratio"], r["paragraphs"] = check_long(case, src, r["output"])
        r["tail_seconds"] = r["chunk_seconds"][-1]
        print(name, case["id"], mode, f"total={r['total']}s tail={r['tail_seconds']}s ratio={r['ratio']} paras={r['paragraphs']}",
              r["fails"] or "OK", flush=True)
    results.append(dict(id=case["id"], chars=len(src), chunks=chunks, runs=runs))

(OUT / f"long-{name}.json").write_text(json.dumps(dict(model=row, prefix_tokens=len(prefixes[None][0]), results=results),
                                                   indent=2, ensure_ascii=False))
