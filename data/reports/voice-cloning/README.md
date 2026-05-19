# Voice Cloning Reports

## 阅读入口

- [cosyvoice-materials.md](./cosyvoice-materials.md)：看原始参考声音、参考文本和目标文本
- [cosyvoice-smoke.md](./cosyvoice-smoke.md)：看每个 smoke case 的输入、输出和回转识别
- [cosyvoice-benchmark.md](./cosyvoice-benchmark.md)：看加载模型、注册声音、批量克隆耗时
- [user-tobe.md](./user-tobe.md)：用户自录声音的格式转换、自动参考文本、生成结果和回转验收

## 当前结论

```text
CosyVoice2-0.5B 在当前机器上可用 CPU 跑通 zero-shot voice cloning
当前 smoke 不是 MPS/GPU 加速路线
参考音频必须 <= 30s，ref30s 实际 31.64s 所以不可直接用
批量方式应加载一次模型，再 add_zero_shot_spk 注册参考声音，然后循环目标文本生成
```

## 关键文件

- 运行脚本：[run_cosyvoice.py](../../../scripts/run_cosyvoice.py)
- benchmark 脚本：[benchmark_cosyvoice.py](../../../scripts/benchmark_cosyvoice.py)
- benchmark 原始 JSON：`data/reports/voice-cloning/cosyvoice-benchmark.json`
