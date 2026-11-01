# MLX 轻量候选验证

> 历史阶段：5 条探针。Qwen 全量、Apple 转写和 VAD 后续已完成，见 [补测](./priority-stt.md)；日常选择以 [当前决策](../../docs/stt-research.md) 为准。下文“后续进入 100 条”等仅是当时计划

2026-10-30，M4 Max / 64 GiB。两模型各完成 5 条、均正常退出。这是可用性小样本，不替代 100 条正式排名

## 方法与边界

- 固定冻结集内 2 中文、2 混读、1 英文，共 37.702 秒；PCM16/16k 单声道预载 float32，无 VAD、无热词、自动语言，顺序运行
- Qwen 0.6B 8bit，temperature=0、max_tokens=256；MLX Whisper turbo FP16，temperature=0、不沿用上一段文本。MLX 默认贪心与旧 whisper.cpp beam5 不同，不能归因成纯后端差距
- 新模型只测一轮，旧模型提取正式轮同样本记录，并非同一时刻重跑；未持续监控其他应用 GPU 负载。耗时仅为本轮观察，不能作为严格速度排名
- 加载包含模块导入，首次编译/系统缓存可能影响结果；不将首次加载直接解释为模型常态启动成本
- RSS 与 MLX 分配峰值是不同口径，不相加；RSS 不代表完整统一内存占用

## 本轮结果

| 模型 | 5 条识别秒数 | 加载秒数 | 预热秒数 | RSS 峰值 GiB | MLX 分配峰值 GiB |
|---|---:|---:|---:|---:|---:|
| qwen | 0.692 | 23.22 | 1.49 | 1.30 | 1.75 |
| whisper | 11.576 | 79.88 | 6.14 | 1.73 | 2.31 |

## 同样本历史对照

| 模型 | 5 条秒数 | 中文错误/字 | 混读错误/单元 | 英文错误/词 |
|---|---:|---:|---:|---:|
| fun-asr-nano--fun-asr-nano-2512--cpu | 5.958 | 0/36 | 3/71 | 0/27 |
| sherpa-onnx--sensevoice-int8-2024-07-17--cpu | 0.541 | 2/36 | 5/71 | 0/27 |
| whisper-cpp--large-v3-turbo-q5_0--metal | 3.307 | 2/36 | 16/71 | 0/27 |
| qwen | 0.692 | 2/36 | 7/71 | 0/27 |
| whisper | 11.576 | 3/36 | 21/71 | 0/27 |

## 原始答案与逐条输出

### aishell-test-05000

原音：`data/input/fair-stt/audio/aishell-test-05000.wav`

参考：在战区上空形成有效韧的信息网络

- fun-asr-nano--fun-asr-nano-2512--cpu：在战区上空形成有效韧的信息网络。
- sherpa-onnx--sensevoice-int8-2024-07-17--cpu：在战区上恐形成有效任的信息网络。
- whisper-cpp--large-v3-turbo-q5_0--metal：在战区上恐形成有效任的信息网络
- qwen：在战区上，恐形成有效任的信息网络。
- whisper：在站区上恐形成有效任的信息网络

### aishell-test-06850

原音：`data/input/fair-stt/audio/aishell-test-06850.wav`

参考：视频中国三比一大胜俄罗斯独占女排世界杯榜首

- fun-asr-nano--fun-asr-nano-2512--cpu：视频中国三比一大胜俄罗斯，独占女排世界杯榜首。
- sherpa-onnx--sensevoice-int8-2024-07-17--cpu：视频中国3比1大胜俄罗斯独占女排世界杯榜首。
- whisper-cpp--large-v3-turbo-q5_0--metal：视频中国3比1大胜俄罗斯独占女排世界杯榜首
- qwen：视频中国三比一大胜俄罗斯，独占女排世界杯榜首。
- whisper：视频中国3比1大胜俄罗斯独占女排世界杯榜首

### ascend-test-01058

原音：`data/input/fair-stt/audio/ascend-test-01058.wav`

参考：对因为就是有有的甚至就是老师布置作业就是他可以创建一个group

- fun-asr-nano--fun-asr-nano-2512--cpu：对，因为就是有有的甚至就是老师布置作业，就是他会创建一个group。
- sherpa-onnx--sensevoice-int8-2024-07-17--cpu：对，因为就是有有的甚至就是老师布置作业，就是他会创建一个group。
- whisper-cpp--large-v3-turbo-q5_0--metal：因为有的甚至就是老师 布置作业就是他会创建一个group
- qwen：对，因为就是有有的甚至就是老师布置作业，就是他会创建一个group。
- whisper：对,因为有的甚至就是老师布置作业,就是他会创建一个group

### ascend-test-00312

原音：`data/input/fair-stt/audio/ascend-test-00312.wav`

参考：呃怎么之类的就是我们希望透过多轮就是monitor的方式然后最后让这个system可以帮助我们完成某一项任务

- fun-asr-nano--fun-asr-nano-2512--cpu：呃，什么之类的，就是我们希望透过多轮，就是monitor的方式，然后最后让这个system可以帮助我们完成某一项任务。
- sherpa-onnx--sensevoice-int8-2024-07-17--cpu：呃，怎么之类的，就是我们希望透过多轮就是mon turn的方式，然后最后让这个stem可以帮助我们完成某一项任务。
- whisper-cpp--large-v3-turbo-q5_0--metal：什么之类的,我们希望透过多轮multi-turn的方式,最后让这个system可以帮助我们完成某项任务
- qwen：呃，什么之类的，就是我们希望透过多轮，就是multi turn的方式，然后最后让这个系统可以帮助我们完成某一项任务。
- whisper：我們希望透過多輪的方式,最後讓這個系統可以幫助我們完成某項任務

### librispeech-test-02130

原音：`data/input/fair-stt/audio/librispeech-test-02130.wav`

参考：SHE MAKES EFFORT AFTER EFFORT TREMBLING WITH EAGERNESS AND WHEN SHE FAILS TO REPRODUCE WHAT SHE SEES SHE WORKS HERSELF INTO A FRENZY OF GRIEF AND DISAPPOINTMENT

- fun-asr-nano--fun-asr-nano-2512--cpu：She makes effort after effort, trembling with eagerness. And when she fails to reproduce what she sees, she works herself into a frenzy of grief and disappointment.
- sherpa-onnx--sensevoice-int8-2024-07-17--cpu：She makes effort after effort trembling with eagerness. And when she fails to reproduce what she sees, she works herself into a frenzy of grief and disappointment.
- whisper-cpp--large-v3-turbo-q5_0--metal：She makes effort after effort, trembling with eagerness, and when she fails to reproduce what she sees, she works herself into a frenzy of grief and disappointment.
- qwen：She makes effort after effort, trembling with eagerness, and when she fails to reproduce what she sees, she works herself into a frenzy of grief and disappointment.
- whisper： She makes effort after effort, trembling with eagerness, and when she fails to reproduce what she sees, she works herself into a frenzy of grief and disappointment.

## 决策与产物

- Qwen 通过轻量门槛，值得后续进入冻结 100 条正式对照，但 5 条不足以替换 Nano 质量主线
- mlx-whisper 可运行且本轮识别快于音频时长，但混读省略明显、首次加载偏长；暂不优先扩大，保留已有 whisper.cpp turbo Q5 基线
- Apple SpeechTranscriber 可用，已安装 zh_CN/zh_TW；仅完成可用性查询，未完成转写，不列入质量比较
- 模型走固定全局 Hugging Face 缓存，主权重 SHA256 已核对；隔离环境未改变主工程依赖
- 原始输出、版本、固定 revision、文件哈希及进程退出记录：`data/outputs/mlx-probe/`
- 脚本：`scripts/research/stt/mlx-probe.py`、`run-mlx-probe.py`、`report-mlx-probe.py`；环境：`.temp/playground/mlx-stt/.venv`
- 两份模型下载分别 220.85 秒与 281.04 秒；此前网络低速为历史准备问题，不作为推理性能证据

## 仓库归档

本报告由任务文档整理，数值未重跑或改写。小体积证据见 [证据索引](stt-evidence/README.md)，环境、输入恢复和执行顺序见 [复现说明](../../docs/reproducibility.md)。上文 `data/input` / `data/outputs` 路径均为本地物料，不随 Git 分发
