"""限速版 LoRA 训练入口：训练期间尽量不拖慢日常使用；从项目根运行

用法：.venv/bin/python scripts/research/postprocess/lora_train.py [--pause 秒] [--memory-gb GB] [--nice N] \\
      --config configs/postprocess/lora-train-v2.yaml --model <4B 模型目录>
除下面三项外，其余参数原样交给 mlx_lm lora：
- 不锁内存：mlx-lm 训练时会把可锁定内存设到系统建议上限（64 GB 的机器上约 52 GB），锁住的内存不能换出，
  其他程序就容易卡；这里跳过这一步，并用 --memory-gb 给 MLX 设上限（默认 16 GB）
- --nice：降低进程优先级（默认 10），前台程序优先
- --pause：每一步之间停一会儿（默认 0.5 秒），给 GPU 留出空隙；训练总时间会相应变长
"""
import argparse
import functools
import os
import sys
import time

import mlx.core as mx
from mlx_lm import lora
from mlx_lm.tuner import trainer

ap = argparse.ArgumentParser(add_help=False)
ap.add_argument("--pause", type=float, default=0.5)
ap.add_argument("--memory-gb", type=float, default=16)
ap.add_argument("--nice", type=int, default=10)
args, rest = ap.parse_known_args()

os.nice(args.nice)
mx.set_memory_limit(int(args.memory_gb * 2**30))
trainer.maybe_set_recommended_wired_limit = lambda: None


def paced(*a, **k):
    for batch in trainer.iterate_batches(*a, **k):
        yield batch
        time.sleep(args.pause)


lora.train = functools.partial(trainer.train, iterate_batches=paced)
sys.argv = ["mlx_lm.lora", *rest]
lora.main()
