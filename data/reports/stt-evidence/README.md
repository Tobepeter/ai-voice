# STT 评测证据快照

2026-10-30 从既有本地实验整理。保留小体积的可核对材料，原始音频、完整逐条输出、运行环境仍留在原位置，不随 Git 分发。目录合计约 170 KiB

| 文件 | 内容 |
|---|---|
| `index.json` | 每份证据的原路径、字节数、SHA256、提取处理 |
| `fair-manifest.json` | 103 条样本的来源、split/行号、参考、许可与原音/规范化文件哈希 |
| `fair-summary.json` / `fair-audit.json` | 原 20 配置的性能、质量摘要与完成性检查 |
| `mlx-models.json` / `mlx-file-audit.json` | 固定 HF revision、历史下载耗时与文件哈希；模型清单移除了本机绝对缓存路径 |
| `mlx-requirements.txt` / `mlx-audit.json` | 探针当时的环境快照和完成性检查，不包含后来 UI / OpenCC |
| `priority-summary.json` / `priority-vad-scores.json` / `priority-audit.json` | Qwen、VAD、长音频补测摘要与完成性检查 |
| `priority-manifest.json` | 中文受控拼接/英文自然录音的时长与文件哈希 |

除 `mlx-models.json` 移除绝对路径外，其余文件为原字节副本；没有改分、重跑或选择最好轮次。`index.json` 中的 source 是本地原始路径，仅用于追溯

清单内公开参考文本保留各数据集来源与许可记录，音频不重分发；使用、再分发前应核对原数据集条款。行号不等于不可变数据版本，已有哈希用于识别漂移，不保证源文件始终可下载

完整结论见 [当前选型](../../../docs/stt-research.md)、[原基线](../fair-stt-2026-10-30.md)、[补测](../priority-stt-2026-10-30.md)、[MLX 探针](../mlx-probe-2026-10-30.md)。环境与恢复边界见 [复现说明](../../../docs/reproducibility.md)
