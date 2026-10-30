# 高优先级 STT 验证结果

> 本文保留补测当时的结果与阶段判断。后续 UI 与用户朗读已完成，当前日常优先 Qwen；见 [选型结论](../../docs/stt-research.md) 和 [UI](../../scripts/README.md)

2026-10-30，M4 Max / 64 GiB。本轮完成 Qwen 全量、Apple 原生探针、FSMN-VAD 与长音频分段实验

## Qwen 100 条与历史基线

- 冻结集 100 条真人语音 / 569.686 秒，另加 3 条纯静音；固定 20 条再测三轮，共 163 次。质量仍排除含 [UNK] 的 4 条，使用原规范化评分脚本
- Qwen 固定原 0.6B 8bit revision、MLX、temperature=0、max_tokens=256、无热词/无 VAD/自动语言。输入预加载，加载和预热不计入识别耗时
- 本轮与历史基线不是同一时刻重跑；没有持续采样外部 GPU 负载，CPU 与 MLX 路线不同，速度是实际配置观察，不作纯模型或纯后端归因

| 配置 | 100 条秒数 | RSS 峰值 GiB | 中文 CER | 混读 MER | 英文 WER |
|---|---:|---:|---:|---:|---:|
| fun-asr-nano--fun-asr-nano-2512--cpu | 99.67 | 6.07 | 1.06% | 10.34% | 1.18% |
| sherpa-onnx--sensevoice-int8-2024-07-17--cpu | 11.25 | 1.08 | 3.72% | 12.11% | 2.35% |
| Qwen 0.6B 8bit / MLX | 19.10 | 1.36 | 2.30% | 9.71% | 2.06% |

Qwen 加载 3.12 秒、预热 1.15 秒，MLX 分配峰值 2.02 GiB，不能和 RSS 相加。20 条测速三轮为 6.14, 5.52, 10.64 秒；波动明显，不能将单次快值作保证。纯静音本轮 3/3 返回空文本

## Apple 原生

固定 zh_CN，使用已有系统资产；4 条中文/混读，另 3 条静音与 135 秒中文压力样本。没有安装英文资产，未测纯英文。不提供包装进程 RSS 排名，因为识别由系统服务执行；耗时含文件读取与分析器初始化，与 Python 纯推理口径不同

| 样本 | 秒数 | 结果 |
|---|---:|---|
| aishell-test-05000 | 0.682 | 在战区上恐形成有效认的信息网络。 |
| aishell-test-06850 | 0.524 | 视频中国三比一大胜俄罗斯独占女排世界杯榜首。 |
| ascend-test-01058 | 0.531 | 对 ，因为就是有有的甚至就是老师布置作业就是他会创建一个 group。 |
| ascend-test-00312 | 0.568 | 呃什么之类的就是我们希望透过多轮就是 molliturn的方式 ，然后最后让这个 system可以帮助我们完成某一项任务。 |
| silence-10s | 0.708 | 我 |
| silence-3s | 0.519 | 空文本 |
| silence-25s | 0.614 | 我 |
| zh-controlled | 1.256 | 完整输出见 apple-extra.json |

中文压力样本错误 7/281（2.49%），纯静音有 2/3 输出“我”。仅小样本，不能认定已替代现有主线

## VAD 与完整转写

复用本地 FSMN-VAD，CPU 4 线程；检测区间前后各留 200ms、合并重叠，空区间直接返回空文本。VAD 100 语音 + 3 静音共 1.822 秒，无整条语音漏检，3 条静音均无语音区间。无整条漏检不代表没有局部切字，以下补测切段后文字指标

| VAD 后配置 | 100 条秒数（含 VAD） | 中文 CER | 混读 MER | 英文 WER |
|---|---:|---:|---:|---:|
| sherpa | 8.96 | 3.89% | 12.11% | 2.35% |
| nano | 107.21 | 1.06% | 10.34% | 1.18% |
| qwen | 16.13 | 2.65% | 9.71% | 2.06% |

VAD 通过本轮纯静音门槛；不同模型切段前后的准确率有得有失，不自动修改日常 CLI 默认设置。VAD 加载单列于 vad.json，流水线汇总时间不含模型加载

## 长音频

- 中文 135.435 秒：20 条 AISHELL + 人工插入静音，有原始参考与时间轴；这是受控拼接压力测试，不冒充连续自然讲话
- 英文 124.993 秒：已有 LibriVox 连续录音，保留原 MP3 与规范化 WAV；没有逐字标准答案，不计算准确率，不能据此声称自然长会议验收完成
- 对比固定 30 秒无重叠切段与 VAD 留边切段；同一模型顺序执行。长样本仅一轮，所有模型参数保持不变

| 模型 | 音频 | 固定切段秒数 | VAD 秒数（含检测） | 中文错误数：固定→VAD |
|---|---|---:|---:|---|
| sherpa | zh-controlled | 1.44 | 1.35 | 14→11 / 281 |
| sherpa | alice-natural | 1.32 | 1.53 | 无标准答案 |
| nano | zh-controlled | 11.03 | 17.51 | 26→2 / 281 |
| nano | alice-natural | 9.54 | 25.72 | 无标准答案 |
| qwen | zh-controlled | 1.25 | 3.18 | 13→7 / 281 |
| qwen | alice-natural | 2.38 | 2.82 | 无标准答案 |

## 结论

- Nano 保留中文质量优先路线；Qwen 成为值得保留的速度/质量折中候选，混读本轮错误率优于 Nano，但中文和英文未超过 Nano
- sherpa 继续作为最低延迟候选；Apple 可用且小样本运行轻快，但混读与静音仍有问题，暂不扩大模型清单
- VAD 应进入后续工程集成：静音保护有效，中文压力样本切段质量改善；有额外调用开销，不能宣传所有场景加速
- 自然长中文、噪声/远场、多说话人和人工字幕边界仍未验收。这轮完成的是两分钟级流水线验证，不等于小时级会议能力

## 证据与复现

- 输出、逐条时间、原始文本、分段、进程状态：`data/outputs/priority-stt-2026-10-30/`
- 原音/参考/时间轴/哈希：原冻结集与 `data/input/priority-stt-2026-10-30/`
- Qwen 固定 revision 与依赖沿用 `data/outputs/mlx-probe-2026-10-30/models.json`、`requirements.txt`
- 脚本位于 `scripts/research/stt-2026-10-30/`：qwen-full.py、vad-probe.py、long-probe.py、vad-asr-probe.py、run-long-probe.py、run-vad-asr-probe.py、report-priority-stt.py；Apple Swift 源码在 `scripts/research/stt-2026-10-30/apple-probe.swift`
- Apple API 核对：[官方文件输入接口](https://developer.apple.com/documentation/speech/speechanalyzer/start(inputaudiofile:finishafterfile:))
- 原始 LibriVox 来源：https://archive.org/download/aliceinwonderland_drama_1310_librivox/aliceinwonderland_00_gerstenberg_128kb.mp3

## 仓库归档

本报告由任务文档整理，数值未重跑或改写。小体积证据见 [证据索引](stt-evidence/README.md)，环境、输入恢复和执行顺序见 [复现说明](../../docs/reproducibility.md)。上文 `data/input` / `data/outputs` 路径均为本地物料，不随 Git 分发
