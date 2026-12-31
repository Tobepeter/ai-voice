"""转写后处理：规则层在命令行进程里直接执行；模型整理在后台的 tidy 子进程里执行（MLX 环境）

整理流程代码、提示词、规则配置和 LoRA 在构建时快照到 dist/stt-postprocess/，路径记在 build_config 里，
研究代码之后再改也不会悄悄改变已构建的 stt；4B 模型或 LoRA 缺失时构建照常完成，只有用到 --tidy 时报错
带屏幕文字整理时，先做屏幕纠错（screen_fix.py），再整理；MLX 环境缺 pypinyin 时跳过纠错并注明原因
"""
from __future__ import annotations

import os
import sys
import time
from pathlib import Path

from .runtime import Failure, bundle_path, config

VARIANTS = ("lora", "base")


def settings():
    value = config().get("postprocess")
    if not value:
        raise Failure("这个构建不含后处理，请重新构建", 2)
    return {key: bundle_path(item) for key, item in value.items()}


def tidy_problem(variant="lora"):
    """整理模型现在能不能用；能用返回 None，不能用返回原因"""
    if not config().get("postprocess"):
        return "这个构建不含后处理，请重新构建"
    value = settings()
    if not value.get("model"):
        return "构建时没找到 4B 整理模型，--tidy 不可用；准备好模型后重新构建"
    if variant == "lora" and not value.get("adapter"):
        return "构建时没找到 LoRA，可以改用 --tidy-model base，或准备好 LoRA 后重新构建"
    if not Path(value["model"]).is_dir():
        return f"整理模型不在本机：{value['model']}"
    return None


def hold():
    """模型留在进程里时一直锁在内存。mlx-lm 只在生成时锁，生成完就松开，闲久了会被系统换出去，下次要读回来十来秒；
    还要配合 engine.py 里设的定时续锁，否则 GPU 闲 2 秒左右又松开。STT_TIDY_WIRED=0 关掉"""
    if os.environ.get("STT_TIDY_WIRED") == "0":
        return
    import mlx.core as mx
    limit = mx.device_info().get("max_recommended_working_set_size")
    if limit:
        mx.set_wired_limit(limit)


def use_code():
    """让快照里的整理代码可以导入，并指向快照里的配置"""
    value = settings()
    os.environ["POSTPROCESS_CONF"] = value["configs"]
    if value["code"] not in sys.path:
        sys.path.insert(0, value["code"])


def rule_names():
    """每组一行：组名、说明、包含的规则"""
    use_code()
    import rules
    return [f"{name}\t{label}：{'、'.join(rules.RULES[r] for r in members)}" for name, (label, members) in rules.GROUPS.items()]


def apply_rules(text, words=(), selected="all", config_path=None):
    """selected 为 all 或逗号分隔的组名；config_path 换一份预设，默认用快照里的 rules.yaml"""
    use_code()
    import rules
    path = Path(config_path).expanduser() if config_path else Path(settings()["configs"]) / "rules.yaml"
    if not path.is_file():
        raise Failure(f"规则配置不存在：{path}", 2)
    preset = rules.load_config(path)
    if selected != "all":
        chosen = [n.strip() for n in selected.split(",") if n.strip()]
        unknown = [n for n in chosen if n not in rules.GROUPS]
        if unknown or not chosen:
            raise Failure(f"未知规则组：{', '.join(unknown) or '（空）'}；可选：{', '.join(rules.GROUPS)}", 2)
        preset["enabled"] = [n for n in rules.GROUPS if n in chosen]
    started = time.perf_counter()
    output, changed = rules.apply(text, words, preset)
    return output, dict(enabled=preset.get("enabled", []), changed=changed, config=str(path),
                        seconds=time.perf_counter() - started)


class Tidy:
    """tidy 子进程里的模型整理；两种变体按需加载、各自常驻"""

    def __init__(self):
        use_code()
        self.cleaners = {}
        self.fixers = {}

    def cleaner(self, variant):
        if variant not in VARIANTS:
            raise Failure(f"未知整理模型：{variant}")
        if variant not in self.cleaners:
            problem = tidy_problem(variant)
            if problem:
                raise Failure(problem)
            value = settings()
            from pipeline import Cleaner
            self.cleaners[variant] = Cleaner(path=value["model"], adapter=value["adapter"] if variant == "lora" else None)
            hold()
        return self.cleaners[variant]

    def fixer(self, variant):
        """屏幕纠错和整理共用同一个模型；构建时 MLX 环境缺 pypinyin 就不可用，返回 None"""
        if not settings().get("screen"):
            return None
        if variant not in self.fixers:
            from screen_fix import ScreenFix
            cleaner = self.cleaner(variant)
            self.fixers[variant] = ScreenFix(cleaner.model, cleaner.tokenizer, cleaner.sampler)
        return self.fixers[variant]

    def settle(self):
        """答复发出去以后清掉生成用的临时缓存，只让模型本身占着锁住的内存"""
        if self.cleaners:
            import mlx.core as mx
            mx.clear_cache()

    def warmup(self, variant):
        started = time.perf_counter()
        already = variant in self.cleaners
        self.cleaner(variant)
        self.fixer(variant)
        return dict(variant=variant, already_ready=already, load_seconds=0 if already else time.perf_counter() - started)

    def screen_fix(self, text, screen, variant):
        fixer = self.fixer(variant)
        if fixer is None:
            return dict(text=text, used=False, reason="unavailable", changes=[], rejected=0, seconds=0)
        return dict(fixer.fix(screen, text), used=True, reason=None)

    def tidy(self, text, variant, metrics=None):
        started = time.perf_counter()
        load = 0 if variant in self.cleaners else None
        cleaner = self.cleaner(variant)
        if load is None:
            load = time.perf_counter() - started
        if not text.strip():
            return dict(text=text, variant=variant, chunks=0, retried=0, fallback=0, load_seconds=load, seconds=0)
        if metrics is None:
            result = cleaner.clean(text.strip())
        else:
            metrics["generations"] = []
            result = cleaner.clean(text.strip(), generations=metrics["generations"])
            metrics["chunks"] = [dict(seconds=t, retried=r, fallback=f) for t, r, f in
                                 zip(result["chunk_seconds"][:128], result["retried"], result["fallback"])]
        return dict(text=result["output"], variant=variant, chunks=len(result["chunks"]), retried=sum(result["retried"]),
                    fallback=sum(result["fallback"]), load_seconds=load, seconds=result["total"])
