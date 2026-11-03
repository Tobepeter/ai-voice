"""屏幕纠错：有屏幕文字时，借屏幕把识别听错的词改回来（人名、英文专名、要看话题才分得清的同音词）；stt 和 screen_eval.py 共用

- 和整理共用同一个 4B：纠错时把 LoRA 的系数临时设成 0，等于原版模型；挂着 LoRA 纠错明显变保守
- 系统提示词 prompt-screen.txt 加示范 screen-fewshot.yaml 做前缀缓存，每次只算屏幕、转写和生成
- 读音校验：模型改过的每一处，中文要拼音相同、含英文的要读音相近才收，其余退回原文；整体比原文长很多（抄了屏幕）也退回
- 屏幕文字超过 SCREEN_LIMIT 只留末尾，通常离光标近；字数越多同音词越难改对，也越慢
"""
import copy
import difflib
import re
import time
from contextlib import contextmanager

import yaml
from pypinyin import lazy_pinyin

from materials import CONF

SCREEN_LIMIT = 500
TOKEN = re.compile(r"[A-Za-z0-9]+|\s+|.", re.S)


def sound(text):
    """读音：中文转无声调拼音，英文转小写，ph 和 f 同音（Phase / Face）"""
    return re.sub(r"[^a-z0-9]", "", "".join(lazy_pinyin(text)).lower()).replace("ph", "f")


def close(a, b):
    x, y = sound(a), sound(b)
    if not x or not y:
        return False
    if re.fullmatch(r"[一-鿿]+", a.strip() + b.strip()):
        return x == y
    return x == y or difflib.SequenceMatcher(None, x, y).ratio() >= 0.5


def check(raw, out):
    """按词对齐（英文整词、中文单字），逐处比较读音；返回（校验后的文字，收下的改动，退回的改动数）"""
    if len(out) > len(raw) * 1.5 + 10:
        return raw, [], 1
    a, b = TOKEN.findall(raw), TOKEN.findall(out)
    ops = difflib.SequenceMatcher(None, a, b, autojunk=False).get_opcodes()
    # 相邻的改动合成一处；夹在两处改动之间、只有空格的「相同」也并进去（tail wind → Tailwind）
    blank = lambda op: op[0] == "equal" and all(t.isspace() for t in a[op[1]:op[2]])
    merged = []
    for k, op in enumerate(ops):
        if merged and merged[-1][0] != "equal" and (op[0] != "equal" or blank(op) and k + 1 < len(ops) and ops[k + 1][0] != "equal"):
            merged[-1] = ("replace", merged[-1][1], op[2], merged[-1][3], op[4])
        else:
            merged.append(op)
    parts, changes, rejected = [], [], 0
    for op, i1, i2, j1, j2 in merged:
        x, y = "".join(a[i1:i2]), "".join(b[j1:j2])
        if op == "equal" or not re.sub(r"[\s，。、？！,.?!/]", "", x + y):
            parts.append(y)
        elif sound(x) == sound(y) or close(x, y):
            parts.append(y)
            changes.append({"from": x.strip(), "to": y.strip()})
        else:
            parts.append(x)
            rejected += 1
    return "".join(parts), changes, rejected


@contextmanager
def lora_off(model):
    layers = [m for _, m in model.named_modules() if hasattr(m, "lora_a")]
    scales = [m.scale for m in layers]
    for m in layers:
        m.scale = 0.0
    try:
        yield
    finally:
        for m, s in zip(layers, scales):
            m.scale = s


def user(screen, text):
    return f"<屏幕>\n{screen}\n</屏幕>\n\n<转写>\n{text}\n</转写>"


class ScreenFix:
    def __init__(self, model, tokenizer, sampler):
        # MLX 只在这里用到，读音校验这些纯函数不依赖它，可以在主环境里测
        import mlx.core as mx
        from mlx_lm import stream_generate
        from mlx_lm.models.cache import make_prompt_cache
        self.mx, self.stream_generate = mx, stream_generate
        self.model, self.tokenizer, self.sampler = model, tokenizer, sampler
        self.base = [{"role": "system", "content": (CONF / "prompt-screen.txt").read_text().strip()}]
        for shot in yaml.safe_load((CONF / "screen-fewshot.yaml").read_text())["shots"]:
            self.base += [{"role": "user", "content": user(shot["screen"], shot["input"])}, {"role": "assistant", "content": shot["output"]}]
        a = self.encode(self.base + [{"role": "user", "content": "甲"}])
        b = self.encode(self.base + [{"role": "user", "content": "乙乙"}])
        n = next(i for i, (x, y) in enumerate(zip(a, b)) if x != y)
        self.prefix, self.cache = a[:n], make_prompt_cache(model)
        with lora_off(model):
            model(mx.array([self.prefix]), cache=self.cache)
            mx.eval([c.state for c in self.cache])

    def encode(self, messages):
        prompt = self.tokenizer.apply_chat_template(messages, add_generation_prompt=True, tokenize=False, enable_thinking=False)
        return self.tokenizer.encode(prompt, add_special_tokens=False)

    def fix(self, screen, text):
        started = time.perf_counter()
        if not text.strip() or not screen.strip():
            return dict(text=text, changes=[], rejected=0, seconds=0)
        ids = self.encode(self.base + [{"role": "user", "content": user(screen.strip()[-SCREEN_LIMIT:], text.strip())}])
        assert ids[:len(self.prefix)] == self.prefix
        cache = copy.deepcopy(self.cache)
        with lora_off(self.model):
            out = "".join(r.text for r in self.stream_generate(self.model, self.tokenizer, self.mx.array(ids[len(self.prefix):]),
                                                          max_tokens=len(text) * 2 + 50, sampler=self.sampler, prompt_cache=cache)).strip()
        fixed, changes, rejected = check(text.strip(), out)
        return dict(text=fixed, changes=changes, rejected=rejected, seconds=round(time.perf_counter() - started, 3))
