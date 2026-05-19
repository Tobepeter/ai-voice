# Voice Cloning Observation

## 入口

这份文件只保留索引，详细内容拆到 `data/reports/voice-cloning/`

- [README.md](./voice-cloning/README.md)：当前结论和阅读入口
- [cosyvoice-materials.md](./voice-cloning/cosyvoice-materials.md)：原始参考声音、参考文本、目标文本
- [cosyvoice-smoke.md](./voice-cloning/cosyvoice-smoke.md)：首轮生成 case、生成文件、SenseVoice 回转结果
- [cosyvoice-benchmark.md](./voice-cloning/cosyvoice-benchmark.md)：模型加载、参考声音注册、批量克隆耗时

## 当前结论

```text
CosyVoice2-0.5B 可以在当前 macOS / Apple Silicon 上用 CPU 跑通
模型加载一次后，可以注册参考声音并批量生成多条目标文本
ref10s 注册耗时约 1.03s，ref27s 注册耗时约 2.22s
注册后单条生成耗时和目标文本长度、参考声音长度都有关，当前样本约 15.58s 到 62.54s
```
