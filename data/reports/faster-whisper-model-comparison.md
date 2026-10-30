# Faster Whisper Model Comparison

> 2026-10-30 修正：后续检查发现旧 large/turbo 缓存没有完整 model.bin，仅有配置与不完整下载，因此下文旧探针的等待时间不能归因于纯推理速度，也不能支持“大模型不适合本机”的结论。补齐权重后的离线统一重测见 [新报告](./fair-stt-2026-10-30.md)，本页保留历史过程

## 范围

本轮尝试比较标准 Whisper 模型序列：

```text
tiny < base < small < medium < large
```

额外尝试：

```text
turbo
```

已完成：

- `tiny`：8 条样本完整跑完
- `base`：8 条样本完整跑完
- `small`：8 条样本完整跑完
- `medium`：修复批量重复加载模型后，8 条样本完整跑完

未执行：

- `large`：尝试单条 `zh-clean-001`，超过约 2 分 50 秒没有产出，已终止
- `turbo`：尝试单条 `zh-clean-001`，超过约 2 分 40 秒没有产出，已终止

## 模型缓存

当前没有把模型下载到项目 `data/models/`

代码里只是：

```text
WhisperModel(model_name, device="cpu", compute_type="int8")
```

没有传 `download_root`、`output_dir`、`cache_dir` 或本地模型路径，所以 `faster-whisper` 通过 Hugging Face Hub 默认缓存消费模型

当前缓存位置：

```text
~/.cache/huggingface/hub
```

当前已出现的模型缓存：

```text
models--Systran--faster-whisper-tiny
models--Systran--faster-whisper-base
models--Systran--faster-whisper-small
models--Systran--faster-whisper-medium
models--Systran--faster-whisper-large-v3
```

当前 Hugging Face hub cache 约：

```text
2.8GB
```

## 汇总指标

> 注意：中文 `WER` 没有分词，参考价值弱；中文优先看 `CER`

### 中文

| model | 样本数 | 平均 CER | 平均 WER | 状态 |
|-------|--------|----------|----------|------|
| tiny | 5 | 0.3783 | 1.8000 | 完整 |
| base | 5 | 0.3129 | 1.2000 | 完整 |
| small | 5 | 0.0950 | 1.0000 | 完整 |
| medium | 5 | 0.1150 | 0.6000 | 完整 |
| large | 0 | - | - | 单条探针超时终止 |
| turbo | 0 | - | - | 单条探针超时终止 |

### 英文

| model | 样本数 | 平均 CER | 平均 WER | 状态 |
|-------|--------|----------|----------|------|
| tiny | 3 | 0.0529 | 0.0634 | 完整 |
| base | 3 | 0.0552 | 0.0738 | 完整 |
| small | 3 | 0.0529 | 0.0634 | 完整 |
| medium | 3 | 0.0434 | 0.0529 | 完整 |
| large | 0 | - | - | 未跑到英文样本 |
| turbo | 0 | - | - | 未跑到英文样本 |

## 观察

- `tiny` 和 `base` 在中文上都不够稳定，错词和繁简混杂明显
- `small` 相比 `base` 的中文质量提升明显，是当前可用性更好的候选
- `medium` 在当前 5 条中文样本上没有明显压倒 `small`，但英文平均指标略好
- 修复模型重复加载后，`medium` 全量 8 条耗时约 48.5 秒，已经不是“一条一分钟”
- `large` 在当前 CPU + int8 路线下交互体验较差，单条中文探针约 2 分 50 秒仍无产物，暂不适合继续全量跑
- `turbo` 单条中文探针约 2 分 40 秒仍无产物，当前未看到单独 turbo 缓存目录，不纳入质量判断
- 英文样本上差距不大，当前样本太少，不适合判断英文模型质量

## 性能修正记录

最初 `medium` 看起来超过 3 分半仍未完成，是因为 CLI 实现有问题：每处理一条音频都会重新创建一次 `WhisperModel`

已修正为：

```text
批量命令启动时加载一次模型
-> 对多个输入文件复用同一个模型实例
```

修正后：

```text
medium / CPU / int8 / 8 条样本总耗时约 48.5 秒
```

官方 faster-whisper README 的 CPU benchmark 也显示，小模型在 CPU 上处理 13 分钟音频是分钟级任务，不是毫秒级任务；CPU 路线可用，但大模型不适合频繁开发回归

## 产物入口

- [tiny 输出](../outputs/faster-whisper/tiny/)
- [base 输出](../outputs/faster-whisper/base/)
- [small 输出](../outputs/faster-whisper/small/)
- [medium 输出](../outputs/faster-whisper/medium/)
- [人工观察汇总](./faster-whisper-observation.md)
- [测试物料清单](./materials-manifest.md)

## 当前建议

开发调试默认：

```text
base
```

中文质量观察默认：

```text
small
```

不建议当前继续全量跑：

```text
large
```

下一步更值得做的是接入 SenseVoice / FunASR，用同一批 8 条物料横向对比中文效果
