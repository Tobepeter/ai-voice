"""在选配置的整理流程，longform.py 和后处理调试台共用；从项目根运行

4B 聊天版 + 示范对话 + 复用系统提示词和示范的前缀缓存
- clean：按句切块后逐块整理，块之间不传上下文。规则判断块里有没有列举，在系统提示词末尾告诉模型要不要排成列表，
  输出和判断不符时追问一轮重来；规则拿不准时（一句话里有「首先……然后」）不加提示，让模型自己判断；分段按规则只在块之间断开；繁体转简体；某块和原文重合度太低、或写得过长时退回这块的原文
- whole：整段一次交给模型，只作对照
adapter 指向 LoRA 产物目录时加载 LoRA；shots=False 时不放示范对话
prompt 选提示词：full 是 prompt.txt 加长版列举提示；lora 是 prompt-lora.txt 加短版提示，LoRA 就是用它训练的。
mlx-lm 训练 Qwen3.5 时线性注意力逐个 token 计算、很占内存，训练样本必须短，所以 LoRA 配了一份短提示词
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
from guard import limit, rejected
from materials import CONF, OUT, load_shots, load_system_prompt
from scoring import is_list

LIST_HINT = "8. 这次要整理的这段话里有明确的列举，把列举的各项整理为编号列表，其余部分保持句子形式。"
PROSE_HINT = "8. 这次要整理的这段话里没有明确的列举，全部保持原来的句子形式，不要整理成列表。"
LIST_RETRY = "这段话里有明确的列举，把列举的各项整理为编号列表，重新输出整理后的文字。"
PROSE_RETRY = "不要排成列表，保持原来的句子形式，重新输出整理后的文字。"
PROMPTS = {
    "full": dict(system=load_system_prompt, list=LIST_HINT, prose=PROSE_HINT),
    "lora": dict(system=lambda: (CONF / "prompt-lora.txt").read_text().strip(),
                 list="这段有明确的列举，排成编号列表。", prose="这段没有列举，保持句子形式，不要排成列表。"),
}
t2s = OpenCC("t2s").convert


def from_args(argv):
    """解析 [模型名] [--adapter 目录] [--no-shots] [--prompt full|lora]，返回 Cleaner 和用于文件名的配置标签"""
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("model", nargs="?", default="qwen3.5-4b-4bit")
    ap.add_argument("--adapter")
    ap.add_argument("--no-shots", action="store_true")
    ap.add_argument("--prompt", choices=list(PROMPTS), default="full")
    args = ap.parse_args(argv)
    tag = (args.model + (f"+{Path(args.adapter).name}" if args.adapter else "") + ("-noshot" if args.no_shots else "")
           + ("" if args.prompt == "full" else f"-{args.prompt}prompt"))
    return Cleaner(args.model, args.adapter, not args.no_shots, args.prompt), tag


class Cleaner:
    def __init__(self, name="qwen3.5-4b-4bit", adapter=None, shots=True, prompt="full", path=None):
        """path 直接给模型目录时不读 models.json（stt 用构建时记下的路径）"""
        self.row = dict(name=name, path=path) if path else {r["name"]: r for r in json.loads((OUT / "models.json").read_text())}[name]
        self.model, self.tokenizer = load(self.row["path"], adapter_path=adapter)
        self.sampler = make_sampler(temp=0.0)
        self.shots = []
        for shot in load_shots() if shots else []:
            self.shots += [{"role": "user", "content": shot["input"]}, {"role": "assistant", "content": shot["output"]}]
        p = PROMPTS[prompt]
        self.system = p["system"]().rstrip()
        self.hints = {True: p["list"], False: p["prose"], None: None}
        self.prefixes = {hint: self.build_prefix(hint) for hint in self.hints.values()}
        self.generate(self.base() + [{"role": "user", "content": "嗯，那个，我们明天再聊吧"}])

    def base(self, hint=None):
        system = self.system + ("\n" + hint if hint else "")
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

    def generate(self, messages, hint=None, max_tokens=2048, generations=None):
        ids = self.encode(messages)
        prefix, prefix_cache = self.prefixes[hint]
        assert ids[:len(prefix)] == prefix
        ids, cache = ids[len(prefix):], copy.deepcopy(prefix_cache)
        pieces = []
        t0 = time.perf_counter()
        for resp in stream_generate(self.model, self.tokenizer, mx.array(ids), max_tokens=max_tokens, sampler=self.sampler,
                                    prompt_cache=cache):
            if generations is not None and not pieces:
                first = time.perf_counter() - t0
            pieces.append(resp.text)
        elapsed = time.perf_counter() - t0
        if generations is not None and pieces and len(generations) < 256:
            count = resp.generation_tokens
            generations.append(dict(first_token_seconds=first, seconds=elapsed, tokens=count,
                                    tokens_per_second=count / elapsed if elapsed else None))
        return "".join(pieces).strip(), round(elapsed, 3)

    def process(self, c, generations=None):
        """整理一块；规则判断要不要成列表，模型输出不符时追问一轮；拿不准时不提示，也不追问"""
        hint, retry = self.hints[c["list"]], {True: LIST_RETRY, False: PROSE_RETRY, None: None}[c["list"]]
        messages = self.base(hint) + [{"role": "user", "content": c["text"]}]
        # 上限比兜底的字数略宽，陷入重复时能早停，又保证停下来的结果一定会被兜底拦住
        cap = limit(c["text"]) * 2 + 40
        out, sec = self.generate(messages, hint, cap, generations)
        retried = c["list"] is not None and is_list(out) != c["list"]
        if retried:
            out, sec2 = self.generate(messages + [{"role": "assistant", "content": out}, {"role": "user", "content": retry}], hint, cap, generations)
            sec = round(sec + sec2, 3)
        # 段落由分段规则决定，块内的空行压成单个换行
        return t2s(re.sub(r"\n\s*\n", "\n", out)), sec, retried

    def whole(self, text):
        out, sec = self.generate(self.base() + [{"role": "user", "content": text}])
        return t2s(out), sec

    def clean(self, text, generations=None):
        chunks = split(text)
        outs, times, retried = zip(*(self.process(c, generations) for c in chunks))
        fallback = [rejected(c["text"], o) for c, o in zip(chunks, outs)]
        kept = [c["text"] if f else o for c, o, f in zip(chunks, outs, fallback)]
        return dict(output=paragraph(chunks, kept), chunks=chunks, chunk_outputs=list(outs), chunk_seconds=list(times),
                    retried=list(retried), fallback=fallback, total=round(sum(times), 3))
