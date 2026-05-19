# CosyVoice Benchmark

## 这篇看什么

这篇只回答性能问题：

```text
加载模型要多久
注册一条参考声音要多久
注册后批量生成每条要多久
```

原始 JSON：

- [cosyvoice-benchmark.json](./cosyvoice-benchmark.json)

测试脚本：

- [benchmark_cosyvoice.py](../../../scripts/benchmark_cosyvoice.py)

## 字段解释

`程序耗时`：这条生成任务从开始调用到 wav 写完，总共花了多久

`生成音频长度`：输出 wav 实际有多长

`RTF`：Real-Time Factor，实时倍率，计算方式是 `程序耗时 / 生成音频长度`

```text
RTF < 1：比实时快
RTF = 1：刚好实时
RTF > 1：比实时慢
```

例子：

```text
程序耗时 15.582s，生成音频长度 12.08s，RTF 1.29
意思是：程序花 15.582 秒，生成了一段 12.08 秒的音频，比实时慢约 29%
```

## 测试设置

运行环境：

```text
macOS / Apple Silicon
CosyVoice2-0.5B
CPU 路线
text_frontend=false
```

测试流程：

```text
加载一次模型
直接生成一条 ref10s + zh-basic 作为对照
注册 ref10s
注册 ref27s
用已注册参考声音批量生成 zh-basic 和 zh-mixed
```

```mermaid
flowchart LR
    A["加载模型<br/>5.859s"] --> B["direct 对照<br/>ref10s + zh-basic<br/>15.045s"]
    B --> C["注册 ref10s<br/>1.03s"]
    C --> D["注册 ref27s<br/>2.221s"]
    D --> E["cached 批量生成<br/>4 条目标声音"]
```

## 总体耗时

模型加载：

```text
5.859s
```

整轮 benchmark：

```text
151.04s
```

```mermaid
pie showData
    title 整轮 benchmark 耗时拆分
    "模型加载" : 5.859
    "参考声音注册" : 3.251
    "direct 生成" : 15.045
    "cached 批量生成" : 126.88
```

结论：

```text
模型加载不是最大耗时
真正慢的是后续每条语音生成
```

## 参考声音注册

ref10s：

- 原始声音：[ref10s.wav](../../input/voice-cloning/refs/aishell3-SSB0005/ref10s.wav)
- 原始文本：[ref10s.txt](../../input/voice-cloning/refs/aishell3-SSB0005/ref10s.txt)

```text
注册耗时 1.03s
```

ref27s：

- 原始声音：[ref27s.wav](../../input/voice-cloning/refs/aishell3-SSB0005/ref27s.wav)
- 原始文本：[ref27s.txt](../../input/voice-cloning/refs/aishell3-SSB0005/ref27s.txt)

```text
注册耗时 2.221s
```

结论：

```text
参考声音注册本身不慢
更长的参考声音注册更慢，但仍在几秒内
```

```mermaid
xychart-beta
    title "参考声音注册耗时"
    x-axis ["ref10s", "ref27s"]
    y-axis "秒" 0 --> 3
    bar [1.03, 2.221]
```

## direct 对照

direct 的意思是：不先注册参考声音，直接把参考声音和目标文本传给 `inference_zero_shot`

ref10s + zh-basic：

- 参考声音：[ref10s.wav](../../input/voice-cloning/refs/aishell3-SSB0005/ref10s.wav)
- 目标文本：[zh-basic.txt](../../input/voice-cloning/texts/zh-basic.txt)
- 生成声音：[zh-basic.ref10s.direct.wav](../../outputs/cosyvoice-benchmark/aishell3-SSB0005/zh-basic.ref10s.direct.wav)

```text
程序耗时 15.045s
生成音频长度 10.92s
RTF 1.378
```

## 单条生成对比

只生成 `ref10s + zh-basic` 一条时，direct 更划算

direct：

```text
模型加载 5.859s
direct 生成 15.045s
合计 20.904s
```

cached：

```text
模型加载 5.859s
注册 ref10s 1.03s
cached 生成 15.582s
合计 22.471s
```

结论：

```text
只生成一条时，注册声音多了 1.03s 开销，整体比 direct 慢约 1.567s
注册声音的价值主要在后续批量复用，不在单条生成
```

## 注册后批量生成

cached 的意思是：先用 `add_zero_shot_spk` 注册参考声音，再用 `zero_shot_spk_id` 复用这条声音生成

ref10s + zh-basic：

- 参考声音：[ref10s.wav](../../input/voice-cloning/refs/aishell3-SSB0005/ref10s.wav)
- 目标文本：[zh-basic.txt](../../input/voice-cloning/texts/zh-basic.txt)
- 生成声音：[zh-basic.ref10s.cached.wav](../../outputs/cosyvoice-benchmark/aishell3-SSB0005/zh-basic.ref10s.cached.wav)

```text
程序耗时 15.582s
生成音频长度 12.08s
RTF 1.29
```

ref10s + zh-mixed：

- 参考声音：[ref10s.wav](../../input/voice-cloning/refs/aishell3-SSB0005/ref10s.wav)
- 目标文本：[zh-mixed.txt](../../input/voice-cloning/texts/zh-mixed.txt)
- 生成声音：[zh-mixed.ref10s.cached.wav](../../outputs/cosyvoice-benchmark/aishell3-SSB0005/zh-mixed.ref10s.cached.wav)

```text
程序耗时 26.735s
生成音频长度 21.56s
RTF 1.24
```

ref27s + zh-basic：

- 参考声音：[ref27s.wav](../../input/voice-cloning/refs/aishell3-SSB0005/ref27s.wav)
- 目标文本：[zh-basic.txt](../../input/voice-cloning/texts/zh-basic.txt)
- 生成声音：[zh-basic.ref27s.cached.wav](../../outputs/cosyvoice-benchmark/aishell3-SSB0005/zh-basic.ref27s.cached.wav)

```text
程序耗时 22.02s
生成音频长度 10.04s
RTF 2.193
```

ref27s + zh-mixed：

- 参考声音：[ref27s.wav](../../input/voice-cloning/refs/aishell3-SSB0005/ref27s.wav)
- 目标文本：[zh-mixed.txt](../../input/voice-cloning/texts/zh-mixed.txt)
- 生成声音：[zh-mixed.ref27s.cached.wav](../../outputs/cosyvoice-benchmark/aishell3-SSB0005/zh-mixed.ref27s.cached.wav)

```text
程序耗时 62.543s
生成音频长度 34.84s
RTF 1.795
```

```mermaid
xychart-beta
    title "注册后批量生成耗时"
    x-axis ["ref10s basic", "ref10s mixed", "ref27s basic", "ref27s mixed"]
    y-axis "秒" 0 --> 70
    bar [15.582, 26.735, 22.02, 62.543]
```

```mermaid
xychart-beta
    title "注册后批量生成 RTF"
    x-axis ["ref10s basic", "ref10s mixed", "ref27s basic", "ref27s mixed"]
    y-axis "RTF" 0 --> 2.5
    bar [1.29, 1.24, 2.193, 1.795]
```

## 观察

批量克隆可行：

```text
模型加载一次
参考声音注册一次
后续可以循环多个目标文本生成
```

当前 CPU 性能不算快：

```text
注册后每条生成仍然比实时慢
当前 RTF 范围是 1.24 到 2.193
```

参考声音和目标文本都会影响耗时：

```text
ref27s 通常比 ref10s 慢
zh-mixed 通常比 zh-basic 生成更长，程序耗时也更长
```

工程建议：

```text
如果只做少量本地样例，CosyVoice2 CPU 可用
如果要大量批处理，当前 Mac CPU 路线偏慢
后续要么尝试更轻的候选，要么找 MPS/CUDA 更顺的路线
```
