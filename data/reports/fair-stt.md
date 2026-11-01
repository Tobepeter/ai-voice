# 本机 STT 统一重测

日期：2026-10-30

已完成 20 / 20 配置。性能使用 100 条真人语音（569.686 秒）+ 3 条静音；质量评分使用其中 96 条完整参考，4 条含 [UNK] 的标注统一排除。所有配置使用同一冻结输入；以下结论只限本批样本

## 本轮决定

已完成 6 引擎、20 配置、3260 次正式调用，另有 20 次预热；有效配置的进程运行时间合计约 4.11 小时，不含下载、排队和废弃重跑。原始录音、参考文本和全部逐条输出均保留

1. 下一步中文／混读的质量主线选 **Fun-ASR-Nano**：这批普通话 CER 1.06%、混读 MER 10.34%、英文 WER 1.18%；100 条约 99.7 秒，峰值 RSS 6.07 GiB。在这台 64 GiB Mac 上资源可接受。纯中文与 Paraformer 的差距只有 3 个编辑错误，不称为普遍胜出；选择 Nano 还考虑了英文与混读表现
2. 快速模式保留 **SenseVoice + sherpa-onnx INT8**：100 条约 11.3 秒，峰值 RSS 1.08 GiB。本批比 FunASR FP32 组合快约 4.6 倍、RSS 约为其 48%，混读和英文分数相同；这是部署组合的收益，不能仅归因为量化
3. Paraformer 保留为中文、较低内存的候选；本批纯英文错误率明显较高，不作为中英文通用默认。Whisper 在 Mac 上优先采用 Metal；若必须使用这条生态，优先保留 turbo Q5 Metal 作为轻量对照，而不是默认用 CPU 跑 large/turbo
4. 不再仅凭 tiny/base 的低资源占用优先选它们：本批中文／混读失误明显，tiny 还出现长串重复。也不因为模型更大就优先 large-v3，其额外成本没有在本批中文结果中换来优势

这是一轮短语音工程选型，不是通用榜单。英文总参考仅 340 词，一两个词就能改变名次；中文 CER、混读 MER 也不是语义错误率。同音人名不作为决定性例子。下一步应沿主线验证真实连续口语、VAD／分段和字幕边界，不继续盲目扩充模型数量

### 同模型 CPU 与 Metal

| whisper.cpp 模型 | CPU 100 条 | Metal 100 条 | 本轮加速 | CPU / Metal 峰值 RSS |
|---|---:|---:|---:|---:|
| base | 128.03s | 9.17s | 14.0× | 0.40 / 0.40 GiB |
| small | 376.85s | 18.98s | 19.9× | 0.87 / 0.87 GiB |
| large-v3-turbo-q5_0 | 1538.61s | 64.87s | 23.7× | 0.93 / 0.86 GiB |
| large-v3-turbo | 1536.70s | 74.80s | 20.5× | 1.91 / 1.91 GiB |
| large-v3 | 1720.36s | 119.04s | 14.5× | 3.96 / 3.97 GiB |

CPU 上 turbo Q5 与 F16 权重版速度几乎相同，但 Q5 峰值 RSS 约减半；量化不保证提速。Metal 的 RSS 仍不是完整 GPU 内存统计，设备切换和解码数值差异也可能造成少量文字变化

所有方案在至少一个零信号静音对照中产生了文字，因此当前比较的是无额外 VAD 的核心识别配置；不能直接把它当成已完成的连续录音／字幕产品。实际接入应包含活动检测和分段验收

## 统一条件

M4 Max / 64 GiB / macOS 26.3；CPU 4 线程，模型独立进程顺序运行。音频统一为 16 kHz 单声道 PCM16，再预读 float32 数组；无额外 VAD、降噪、热词和人工语言提示。Whisper beam=5、temperature=0、不沿用上一条上下文；Nano 禁用随机采样

每配置一次加载、独立样本预热，全量 103 条跑一轮；再对固定 20 条（8 中文/8 混读/4 英文）做三轮测速。主表耗时是全量 100 条真人语音的识别累计，排除加载、预热和静音；重复测速中位数另列。CPU 与 Metal 分表，精度不同是部署方案差异，不据此隔离量化或后端贡献

## 样本覆盖

| 场景 | 条数 | 说话人 | 时长 |
|---|---:|---:|---:|
| AISHELL-1 普通话 | 40 | 20 | 192.266 秒 |
| ASCEND 中英混读 | 40 | 5 | 247.890 秒 |
| LibriSpeech clean test 英文 | 20 | 20 | 129.530 秒 |
| 人工生成零信号 | 3 | — | 3/10/25 秒 |

保留原始录音、参考 TXT、统一输入和来源/哈希。抽样在模型推理前固定；ASCEND 含 test/validation，未训练或调参。参考答案来自数据集，未逐条人工复听。核对输出时发现 4 条 ASCEND 标注含 [UNK]，按参考文本是否含该标记统一排除所有模型的准确率评分，仍保留原音、输出与耗时；因此质量分母为中文 40 / 混读 36 / 英文 20。自然长音频、会议远场、噪声和广泛口音不在本轮覆盖范围；没有把短句拼接冒充连续录音。100 条逐段调用的耗时不能直接等比例推算成一段连续长视频的耗时

## 质量与速度

错误率越低越好：中文 CER；混读 MER 为中文按字、英文按词；英文 WER。均按总编辑错误数/总参考单位微平均。规范化统一繁简、数字、大小写、标点；未做繁简/数字转换的分数在 summary.json 中。三种计分单位不同，不合并成一个总准确率。同音人名仍按标准计分，业务上可低权重看待

### CPU 同条件

| 配置 | 精度 | 中文 CER | 混读 MER | 英文 WER | 100 条耗时 | 实时倍速 | 峰值 RSS |
|---|---|---:|---:|---:|---:|---:|---:|
| sherpa-onnx / sensevoice-int8-2024-07-17 | int8 | 3.7% | 12.1% | 2.4% | 11.25s | 50.6× | 1.08 GiB |
| faster-whisper / tiny | int8 | 26.7% | 92.3% | 5.9% | 33.50s | 17.0× | 0.62 GiB |
| paraformer / paraformer-zh | fp32 | 1.6% | 10.7% | 12.4% | 47.55s | 12.0× | 2.22 GiB |
| sensevoice / small | fp32 | 4.6% | 12.1% | 2.4% | 51.41s | 11.1× | 2.27 GiB |
| faster-whisper / base | int8 | 20.5% | 46.3% | 3.5% | 60.05s | 9.5× | 0.85 GiB |
| fun-asr-nano / fun-asr-nano-2512 | fp32 | 1.1% | 10.3% | 1.2% | 99.67s | 5.7× | 6.07 GiB |
| whisper-cpp / base | f16-weights | 19.6% | 25.7% | 3.2% | 128.03s | 4.4× | 0.40 GiB |
| faster-whisper / small | int8 | 8.3% | 17.7% | 2.1% | 197.72s | 2.9× | 1.29 GiB |
| whisper-cpp / small | f16-weights | 8.8% | 18.8% | 2.1% | 376.85s | 1.5× | 0.87 GiB |
| faster-whisper / turbo | int8 | 5.5% | 16.6% | 0.9% | 832.13s | 0.7× | 2.34 GiB |
| faster-whisper / medium | int8 | 4.6% | 21.1% | 1.5% | 834.16s | 0.7× | 2.13 GiB |
| faster-whisper / large-v3 | int8 | 3.9% | 15.1% | 2.6% | 1326.40s | 0.4× | 3.66 GiB |
| whisper-cpp / large-v3-turbo | f16-weights | 5.8% | 16.5% | 1.2% | 1536.70s | 0.4× | 1.91 GiB |
| whisper-cpp / large-v3-turbo-q5_0 | q5_0 | 5.7% | 17.0% | 1.8% | 1538.61s | 0.4× | 0.93 GiB |
| whisper-cpp / large-v3 | f16-weights | 5.3% | 16.0% | 1.8% | 1720.36s | 0.3× | 3.96 GiB |

### Metal 本机加速（单列）

| 配置 | 精度 | 中文 CER | 混读 MER | 英文 WER | 100 条耗时 | 实时倍速 | 峰值 RSS |
|---|---|---:|---:|---:|---:|---:|---:|
| whisper-cpp / base | f16-weights | 21.2% | 24.7% | 3.5% | 9.17s | 62.1× | 0.40 GiB |
| whisper-cpp / small | f16-weights | 9.2% | 18.2% | 1.2% | 18.98s | 30.0× | 0.87 GiB |
| whisper-cpp / large-v3-turbo-q5_0 | q5_0 | 6.0% | 16.0% | 1.2% | 64.87s | 8.8× | 0.86 GiB |
| whisper-cpp / large-v3-turbo | f16-weights | 6.2% | 15.3% | 1.2% | 74.80s | 7.6× | 1.91 GiB |
| whisper-cpp / large-v3 | f16-weights | 5.3% | 15.3% | 1.8% | 119.04s | 4.8× | 3.97 GiB |

## 能直接核对的文字差别

以下例子展示混读丢失、英语被改写和共同失败，不用同音人名作为优劣依据。它们用于解释现象，排名仍来自全部有效参考；原始录音和数据集参考未逐条人工复听

### ascend-validation-00005 · [原始录音](../input/fair-stt/original/ascend-validation-00005.wav)

| 来源 | 原始文字 |
|---|---|
| 参考答案 | 偶尔跟friends传传messages |
| SenseVoice / FunASR | Oregon friends message. |
| SenseVoice / sherpa | Oregon friendsch messageger. |
| Fun-ASR-Nano | 偶尔跟friends传传message。 |
| whisper.cpp turbo Q5 / Metal | or跟 friends傳傳 message. |

### ascend-test-01019 · [原始录音](../input/fair-stt/original/ascend-test-01019.wav)

| 来源 | 原始文字 |
|---|---|
| 参考答案 | 因为他们如果要sell这个technology他们就要take the responsibility take the risk |
| SenseVoice / FunASR | 因为他们如果要sell这个te，他们就要take a responsibility，take a risk。 |
| SenseVoice / sherpa | 因为他们如果要sell这个te，他们就要take a responsibility，take a risk。 |
| Fun-ASR-Nano | 因为他们如果要sell这个technology，他们就要take the responsibility，take the risk。 |
| whisper.cpp turbo Q5 / Metal | 因为他们如果要sell这个technology,他们就要take the responsibility,take the risk |

### ascend-validation-00315 · [原始录音](../input/fair-stt/original/ascend-validation-00315.wav)

| 来源 | 原始文字 |
|---|---|
| 参考答案 | 所以就会喝一些latte |
| SenseVoice / FunASR | 那就会喝一些辣te。 |
| SenseVoice / sherpa | 你就会喝一些辣te。 |
| Fun-ASR-Nano | 你就会喝一些辣菜。 |
| whisper.cpp turbo Q5 / Metal | 你就会喝一些 辣椒 |

tiny 的明显失败例：ascend-test-00812 的参考为「yeah我现在觉得哦我觉得compare to um」，输出开头为「我想想想想想想想想想想想想想想想想想想想想想想想想想想想想想想想想想想想想想想想想想想想想想想想想想想想想想想想想想想想……」，随后仍在重复。完整文本见 cases.csv；这类插入会大幅拉高 MER，错误率不等于错误句子的比例

## 加载、延迟、稳定性

加载时间含后端导入/初始化及适配器自身校验，不含下载；是当前缓存与系统状态下的测量，不是清空系统页缓存的冷启动基准。RSS 为进程峰值，包含运行时、预读音频和初始化瞬时内存；Mac 统一内存下不能把 RSS 当作完整 GPU 显存统计

| 配置 | 加载 | 预热 | 单条 P50 / P95 | 20 条测速三轮范围（中位数） | RTF（20 条） | 失败调用 / 空白语音 | 静音出字 | 重复变化：原文 / 规范化 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| faster-whisper--base--cpu | 0.98s | 0.55s | 0.57 / 0.77s | 12.53–13.00s（12.71s） | 0.099 | 0 / 0 | 1/3 | 0/20 / 0/20 |
| faster-whisper--large-v3--cpu | 5.52s | 25.37s | 12.70 / 19.85s | 214.21–216.18s（215.54s） | 1.678 | 0 / 0 | 3/3 | 0/20 / 0/20 |
| faster-whisper--medium--cpu | 2.10s | 7.59s | 8.05 / 10.43s | 129.04–143.56s（138.62s） | 1.079 | 0 / 0 | 3/3 | 0/20 / 0/20 |
| faster-whisper--small--cpu | 1.22s | 1.83s | 1.96 / 2.31s | 40.09–46.82s（40.34s） | 0.314 | 0 / 0 | 3/3 | 0/20 / 0/20 |
| faster-whisper--tiny--cpu | 1.36s | 0.28s | 0.29 / 0.46s | 6.08–6.10s（6.09s） | 0.047 | 0 / 0 | 3/3 | 0/20 / 0/20 |
| faster-whisper--turbo--cpu | 2.29s | 8.41s | 8.30 / 8.53s | 167.10–167.24s（167.21s） | 1.302 | 0 / 0 | 3/3 | 0/20 / 0/20 |
| fun-asr-nano--fun-asr-nano-2512--cpu | 13.25s | 0.86s | 0.92 / 1.54s | 21.83–21.96s（21.84s） | 0.170 | 0 / 0 | 2/3 | 0/20 / 0/20 |
| paraformer--paraformer-zh--cpu | 3.85s | 0.47s | 0.47 / 0.51s | 9.46–9.60s（9.58s） | 0.075 | 0 / 0 | 3/3 | 1/20 / 1/20 |
| sensevoice--small--cpu | 4.22s | 0.50s | 0.51 / 0.55s | 10.23–10.34s（10.34s） | 0.081 | 0 / 0 | 2/3 | 1/20 / 0/20 |
| sherpa-onnx--sensevoice-int8-2024-07-17--cpu | 0.65s | 0.06s | 0.10 / 0.19s | 2.48–2.81s（2.68s） | 0.021 | 0 / 0 | 3/3 | 0/20 / 0/20 |
| whisper-cpp--base--cpu | 0.17s | 1.22s | 1.25 / 1.46s | 25.54–25.66s（25.63s） | 0.200 | 0 / 0 | 2/3 | 17/20 / 13/20 |
| whisper-cpp--base--metal | 0.10s | 0.08s | 0.08 / 0.14s | 1.86–1.96s（1.89s） | 0.015 | 0 / 0 | 2/3 | 15/20 / 12/20 |
| whisper-cpp--large-v3--cpu | 0.79s | 16.64s | 17.10 / 18.79s | 348.91–351.03s（349.34s） | 2.720 | 0 / 0 | 3/3 | 7/20 / 5/20 |
| whisper-cpp--large-v3--metal | 0.85s | 0.87s | 1.13 / 1.53s | 26.28–28.82s（27.33s） | 0.213 | 0 / 0 | 3/3 | 7/20 / 4/20 |
| whisper-cpp--large-v3-turbo--cpu | 0.41s | 15.24s | 15.33 / 15.65s | 308.29–308.66s（308.44s） | 2.402 | 0 / 0 | 3/3 | 6/20 / 4/20 |
| whisper-cpp--large-v3-turbo--metal | 0.47s | 0.48s | 0.73 / 0.88s | 15.51–16.21s（15.51s） | 0.121 | 0 / 0 | 3/3 | 7/20 / 4/20 |
| whisper-cpp--large-v3-turbo-q5_0--cpu | 0.19s | 15.37s | 15.37 / 15.60s | 308.12–308.43s（308.30s） | 2.400 | 0 / 0 | 3/3 | 5/20 / 4/20 |
| whisper-cpp--large-v3-turbo-q5_0--metal | 0.20s | 0.52s | 0.65 / 0.71s | 13.97–15.54s（14.63s） | 0.114 | 0 / 0 | 3/3 | 7/20 / 6/20 |
| whisper-cpp--small--cpu | 0.16s | 3.68s | 3.75 / 4.16s | 76.51–76.69s（76.54s） | 0.596 | 0 / 0 | 3/3 | 11/20 / 8/20 |
| whisper-cpp--small--metal | 0.18s | 0.18s | 0.18 / 0.27s | 3.95–4.05s（4.02s） | 0.031 | 0 / 0 | 3/3 | 11/20 / 9/20 |

RTF = 识别耗时 / 音频时长，越小越快；P50/P95 是全量质量轮整条音频完成转写的耗时分布，受音频长度影响，不是流式首字延迟。失败调用按全量轮+三轮测速统计（每配置 163 次）；静音是三个零信号对照，不代表真实环境噪声；重复输出变化仅检查固定 20 条

## 重要修正与边界

whisper.cpp 1.8.4 的 [官方源码 whisper_sample_token_topk](https://github.com/ggml-org/whisper.cpp/blob/v1.8.4/src/whisper.cpp#L6502-L6568) 在 beam 分支使用离散分布抽样；temperature=0 也不保证重复调用文本完全一致。本轮保留正式版本实现，不私改上游算法。两个 Whisper 后端设置同名 beam=5，但不代表算法实现完全等价。重复变化分别记录原文和计分规范化后结果；固定 20 条在首轮与后三轮的质量分数保存在 summary.json 的 speed_panel_quality 中（含 UNK 的一条同样不计质量，实际 19 条），用于观察运行波动，不能择优挑一轮作为主表

这是共享桌面实测，未关闭用户其他应用。发现第一次 large-v3 运行期间外部负载明显升高后，仅停止本测试并归档该次不完整结果，重新完整运行；sherpa 初次 worker 存在无关 torch 导入，也已修复并完整重跑。两份废弃记录不进入主表。重启后的配置增加开跑前负载门槛和每 5 秒主机负载记录，前七个已完成配置没有追溯补造监控。summary.json 保留可用监控样本数/高负载样本数（整机 CPU ≥85% 或 load1 ≥32）；短暂干扰与缓存/温控仍可能影响速度，应结合三轮范围解读，不能把微小耗时差异当作硬件隔离实验结论

Metal 的 base/small/Q5 初次完成全部调用后，在退出阶段触发 GGML 资源释放断言；测试入口补充显式 whisper_free 后，将三组原记录归档并完整重跑。正式汇总只接收进程 exit_code=0 且记录完整的配置。修复发生在计时和峰值采集后，不改变识别参数；已成功退出的 CPU 结果仍有效。

旧 faster-whisper large/turbo 的中止不能判定为推理慢：检查缓存时缺少完整 model.bin，只有配置与 .incomplete。本轮补齐权重并离线运行。新大权重经 SHA256 核验；whisper.cpp large/turbo/Q5 使用官方源权重和官方转换/量化工具生成，结果与固定 HF 发布版字节完全一致

Whisper.cpp 使用安装的 1.8.4 动态库常驻加载，避免 CLI 每条重启。没有额外逐字对齐、分句字幕或说话人分离，因此本表不评价字幕时间戳。公开语料可能存在训练覆盖或基准适配，100 条不能代表所有应用，也不应把很小差距视为普遍优劣

## 可复核产物

- [全量汇总 CSV](../outputs/fair-stt/summary.csv)
- [逐条原文、模型输出、错误率与原始音频路径 CSV](../outputs/fair-stt/cases.csv)
- [汇总 JSON：重复测速三轮、原始分数等](../outputs/fair-stt/summary.json)
- [相对 sherpa 的成对不确定性](../outputs/fair-stt/paired-uncertainty.json)：按说话人进行 2000 次 cluster bootstrap，负差值为错误率降低；仅反映本批样本的抽样波动，不包含完整的解码运行波动，也不能消除公开集偏差
- [冻结物料清单](../input/fair-stt/manifest.json)
- [物料完整性审计](../outputs/fair-stt/input-audit.json)：原始/预处理文件哈希、参考 TXT、格式、时长与去重
- [配置与输出完整性审计](../outputs/fair-stt/audit.json)：20 配置、相同输入和调用顺序、3260 次调用、汇总与明细一致
- [逐条音频与答案入口](../input/fair-stt/README.md)
- [进程状态及失败记录](../outputs/fair-stt/status.json)
- 每配置目录保留 info.json、rows.jsonl、process.log、process.json；完整 103 条总耗时与静音原始输出可查

## 来源

- [AISHELL-1](https://www.openslr.org/33/)：Apache 2.0；[取样镜像](https://huggingface.co/datasets/TwinkStart/AISHELL-1)
- [ASCEND 官方数据卡](https://huggingface.co/datasets/CAiRE/ASCEND)：CC-BY-SA 4.0
- [LibriSpeech](https://www.openslr.org/12/)：CC BY 4.0；[取样仓库](https://huggingface.co/datasets/openslr/librispeech_asr)
- [faster-whisper](https://github.com/SYSTRAN/faster-whisper)、[whisper.cpp](https://github.com/ggml-org/whisper.cpp)
