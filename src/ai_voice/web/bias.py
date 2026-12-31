"""Qwen3-ASR 的热词：解码时加分，不占提示词

热词切成 token 建前缀树。模型每写一小块：任何位置都给热词第一块加 START 分；输出末尾已接上某个热词的前几块时，
给下一块加 CONT 分。刚写完一个热词的下一步不加开头分，免得热词接热词停不下来（REPL → TUI → TUI…）
分数实测 3/8 到 4/12 合适，6/16 起开始失控；3,000 个词也不变慢。实验见任务目录 research/hotwords.md
挂在 mlx_audio 的 logits_processors 上：它只在 repetition_penalty 为真时才建处理器列表，所以识别时传 1.0（不惩罚），
并临时替换 make_logits_processors 返回加分器
"""
from __future__ import annotations

import contextlib
import re

START, CONT = 4, 12
LIMIT = 5000
# 一段话里同一截连着出现 4 次以上，或者字数远超音频时长，按失控处理，去掉加分重跑这一段
REPEAT = re.compile(r"(.{2,}?)\1{3,}")


class Bias:
    def __init__(self, tokenizer, words, start=START, cont=CONT):
        self.start, self.cont = start, cont
        self.mark = tokenizer.convert_tokens_to_ids("<asr_text>")
        self.next = {}
        self.ends = {}
        for word in words:
            for variant in {word, " " + word} if word[0].isascii() else {word}:
                ids = tuple(tokenizer.encode(variant, add_special_tokens=False))
                if not ids:
                    continue
                self.ends[ids] = word
                for k in range(len(ids)):
                    self.next.setdefault(ids[:k], set()).add(ids[k])
        self.depth = max(map(len, self.ends), default=0)
        self.heads = self.next.get((), set())
        self.head_ids = None
        self.reset()

    def reset(self, changes=None):
        """每段识别前清空：forced 记每个输出位置是不是被加分改了选择，found 记写完的热词"""
        self.changes = changes
        self.top = None
        self.forced = []
        self.found = []

    def __call__(self, tokens, logits):
        import mlx.core as mx
        hist = tokens.tolist()
        if self.mark not in hist:
            return logits
        gen = hist[len(hist) - hist[::-1].index(self.mark):]
        if gen:
            self.forced.append(self.top is not None and gen[-1] != self.top)
        self.top = None
        done = False
        for k in range(1, min(self.depth, len(gen)) + 1):
            word = self.ends.get(tuple(gen[-k:]))
            if word:
                self.found.append((len(gen) - k, len(gen), word, any(self.forced[-k:])))
                done = True
        # 热词开头每一步都一样，算一次存着；接续的下一块通常只有几个，按步算。两种都有的只算接续分
        follow = {t for k in range(1, min(self.depth, len(gen)) + 1) for t in self.next.get(tuple(gen[len(gen) - k:]), ())}
        heads = bool(self.heads) and not done
        if not follow and not heads:
            return logits
        self.top = int(mx.argmax(logits, axis=-1).item())
        original = logits
        if heads:
            if self.head_ids is None:
                self.head_ids = mx.array(sorted(self.heads))
            logits = logits.at[:, self.head_ids].add(self.start)
        if follow:
            extra = [self.cont - self.start if heads and t in self.heads else self.cont for t in follow]
            logits = logits.at[:, mx.array(list(follow))].add(mx.array(extra, dtype=logits.dtype))
        if self.changes is not None and len(self.changes) < 8:
            # 只观察加分使第一名变化的步，不保留词或 token 编号
            winner = int(mx.argmax(logits, axis=-1).item())
            if winner != self.top:
                before, after = original[0], logits[0]
                self.changes.append(dict(position=len(gen),
                    rank_before=int(mx.sum(before > before[winner]).item()) + 1, rank_after=1,
                    probability_before=float(mx.softmax(before)[winner].item()),
                    probability_after=float(mx.softmax(after)[winner].item())))
        return logits

    def words(self):
        """写完的热词；「Claude」被更长的「Claude Code」盖住时只留长的"""
        spans = self.found
        return [dict(word=w, forced=f) for s, e, w, f in spans
                if not any(s2 <= s and e <= e2 and (s2, e2) != (s, e) for s2, e2, _, _ in spans)]


def runaway(text, seconds):
    return bool(REPEAT.search(text)) or len(text) > seconds * 15 + 20


@contextlib.contextmanager
def installed(bias):
    import mlx_audio.lm.sample_utils as sample_utils
    original = sample_utils.make_logits_processors
    sample_utils.make_logits_processors = lambda **_: [bias]
    try:
        yield
    finally:
        sample_utils.make_logits_processors = original
