"""在选配置的整理流程，longform.py 和后处理调试台共用；从项目根运行

4B 聊天版 + 示范对话 + 复用系统提示词和示范的前缀缓存
- clean：按句切块后逐块整理，块之间不传上下文。规则判断块里有没有列举，在系统提示词末尾告诉模型要不要排成列表，
  输出和判断不符时追问一轮重来；规则拿不准时（一句话里有「首先……然后」）不加提示，让模型自己判断；分段按规则只在块之间断开；繁体转简体；某块和原文重合度太低时退回这块的原文
- whole：整段一次交给模型，只作对照
"""
import copy
import json
import re
import sys
import time
from pathlib import Path

import mlx.core as mx
from mlx_lm import load, stream_generate
from mlx_lm.models.cache import make_prompt_cache
from mlx_lm.sample_utils import make_sampler
from opencc import OpenCC

sys.path.insert(0, str(Path(__file__).parent))
from chunking import paragraph, split
from guard import THRESHOLD, coverage
from materials import OUT, load_shots, load_system_prompt
from scoring import is_list

LIST_HINT = "8. 这次要整理的这段话里有明确的列举，把列举的各项整理为编号列表，其余部分保持句子形式。"
PROSE_HINT = "8. 这次要整理的这段话里没有明确的列举，全部保持原来的句子形式，不要整理成列表。"
LIST_RETRY = "这段话里有明确的列举，把列举的各项整理为编号列表，重新输出整理后的文字。"
PROSE_RETRY = "不要排成列表，保持原来的句子形式，重新输出整理后的文字。"
t2s = OpenCC("t2s").convert


class Cleaner:
    def __init__(self, name="qwen3.5-4b-4bit"):
        self.row = {r["name"]: r for r in json.loads((OUT / "models.json").read_text())}[name]
        self.model, self.tokenizer = load(self.row["path"])
        self.sampler = make_sampler(temp=0.0)
        self.shots = []
        for shot in load_shots():
            self.shots += [{"role": "user", "content": shot["input"]}, {"role": "assistant", "content": shot["output"]}]
        self.prefixes = {hint: self.build_prefix(hint) for hint in (None, LIST_HINT, PROSE_HINT)}
        self.generate(self.base() + [{"role": "user", "content": "嗯，那个，我们明天再聊吧"}])

    def base(self, hint=None):
        system = load_system_prompt().rstrip() + ("\n" + hint if hint else "")
        return [{"role": "system", "content": system}] + self.shots

    def encode(self, messages):
        prompt = self.tokenizer.apply_chat_template(messages, add_generation_prompt=True, tokenize=False, enable_thinking=False)
        return self.tokenizer.encode(prompt, add_special_tokens=False)

    def build_prefix(self, hint):
        a = self.encode(self.base(hint) + [{"role": "user", "content": "甲"}])
        b = self.encode(self.base(hint) + [{"role": "user", "content": "乙乙"}])
        n = next(i for i, (x, y) in enumerate(zip(a, b)) if x != y)
        cache = make_prompt_cache(self.model)
        self.model(mx.array([a[:n]]), cache=cache)
        mx.eval([c.state for c in cache])
        return a[:n], cache

    def generate(self, messages, hint=None):
        ids = self.encode(messages)
        prefix, prefix_cache = self.prefixes[hint]
        assert ids[:len(prefix)] == prefix
        ids, cache = ids[len(prefix):], copy.deepcopy(prefix_cache)
        pieces = []
        t0 = time.perf_counter()
        for resp in stream_generate(self.model, self.tokenizer, mx.array(ids), max_tokens=2048, sampler=self.sampler,
                                    prompt_cache=cache):
            pieces.append(resp.text)
        return "".join(pieces).strip(), round(time.perf_counter() - t0, 3)

    def process(self, c):
        """整理一块；规则判断要不要成列表，模型输出不符时追问一轮；拿不准时不提示，也不追问"""
        hint, retry = {True: (LIST_HINT, LIST_RETRY), False: (PROSE_HINT, PROSE_RETRY), None: (None, None)}[c["list"]]
        messages = self.base(hint) + [{"role": "user", "content": c["text"]}]
        out, sec = self.generate(messages, hint)
        retried = c["list"] is not None and is_list(out) != c["list"]
        if retried:
            out, sec2 = self.generate(messages + [{"role": "assistant", "content": out}, {"role": "user", "content": retry}], hint)
            sec = round(sec + sec2, 3)
        # 段落由分段规则决定，块内的空行压成单个换行
        return t2s(re.sub(r"\n\s*\n", "\n", out)), sec, retried

    def whole(self, text):
        out, sec = self.generate(self.base() + [{"role": "user", "content": text}])
        return t2s(out), sec

    def clean(self, text):
        chunks = split(text)
        outs, times, retried = zip(*(self.process(c) for c in chunks))
        fallback = [coverage(c["text"], o) < THRESHOLD for c, o in zip(chunks, outs)]
        kept = [c["text"] if f else o for c, o, f in zip(chunks, outs, fallback)]
        return dict(output=paragraph(chunks, kept), chunks=chunks, chunk_outputs=list(outs), chunk_seconds=list(times),
                    retried=list(retried), fallback=fallback, total=round(sum(times), 3))
