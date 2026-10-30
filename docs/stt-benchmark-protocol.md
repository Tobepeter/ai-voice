# 2026-10-30 统一 STT 重测协议

> 本文限定为原 20 配置统一重测；其中 Qwen/MLX 未接入的描述指这一阶段。后续补测见 [补测报告](../data/reports/priority-stt-2026-10-30.md)，当前选择见 [决策](./stt-research.md)

用户授权自主定样、补跑、长时间执行；不需要用户选择候选音频

状态：20/20 配置已完成，3260 次正式调用与 20 次预热，最终进程全部正常退出；汇总、物料及输出完整性检查和 6 项测试通过。[结果报告](../data/reports/fair-stt-2026-10-30.md)

## 冻结数据

- 100 条真人语音：AISHELL-1 普通话 40 条/20 位说话人（192.266 秒），ASCEND 中英混读 40 条/5 位说话人（247.890 秒），非 dummy LibriSpeech clean test 英文 20 条/20 位说话人（129.530 秒）
- 真人总长 569.686 秒，另有 3/10/25 秒零信号静音，合计 103 条、607.686 秒
- ASCEND 使用 test + validation，不做模型训练或调参；所有选择在看模型输出前完成
- 原始文件、参考 TXT、统一 PCM16 WAV、来源/说话人/split/文件哈希：`data/input/fair-2026-10-30/manifest.json`
- Manifest SHA256：`d4cb8a81b523a76a61de4cf6c55c87d58bfbe33f3268a45b492f0e45bfe97c7d`
- 文件完整性与去重已验证；参考文本采用数据集标注，未逐条人工复听验收。输出核对阶段发现 4 条 ASCEND 参考含 [UNK]，按此统一规则排除全部模型的准确率评分，性能输入保持冻结的 100 条，质量有效 96 条；排除记录 quality-exclusions.json。格式规范化补正为先 an2cn 再 cn2an，以统一 1万亿/一万亿；不改变任何模型输出或推理耗时
- 不是代表所有中文口音/噪声/会议的正式榜单；本轮没有具备独立参考答案的自然连续长音频，因此不把短句拼接成“长音频测试”

## 配置范围

- CPU 主表：SenseVoice/FunASR FP32、SenseVoice/sherpa INT8、Paraformer FP32、Nano FP32
- faster-whisper CPU INT8：tiny/base/small/medium/large-v3/turbo
- whisper.cpp：base/small/large-v3/large-v3-turbo/large-v3-turbo-q5_0，分别 CPU 和 Metal
- 合计 20 配置，现有 6 引擎；Qwen3-ASR/MLX/FireRed 等只有调研记录、没有已有接入，不混称为漏跑配置
- 明确区分 CPU 同硬件比较和 Metal 本机加速比较；FP32、F16、INT8、Q5 不是精度完全相同的后端隔离实验

## 统一条件与计时

- 同一 M4 Max/64 GiB，CPU 4 线程，独立进程顺序推理，禁止并发跑模型
- 统一 16 kHz 单声道 PCM16、预读 float32 数组；不降噪、不额外 VAD、不热词、不人工语言提示
- Whisper beam=5、temperature=0、不温度回退、不沿用上一条上下文；Nano 关闭随机采样；不追加逐字强制对齐。注意 whisper.cpp 1.8.4 官方 beam 实现内部仍做离散分布抽样，temperature=0 不保证重复文本相同；两个后端同名参数不等于相同解码算法，保留正式版实现并报告原文/规范化稳定性与固定 19 条有效参考的四轮质量，不择优挑轮次
- 每个配置模型只加载一次，用不在评测集中的原 `zh-clean-001.wav` 预热
- 全 103 条运行一轮，质量与总耗时使用这一轮；另选固定 20 条（8 中文/8 混读/4 英文，冻结顺序中各组前几条）测速三轮，报告三轮时间和中位数
- 主表识别耗时与 RTF 仅针对 100 条真人语音，静音耗时单列或在完整 103 条总时长中保留；加载+后端导入、预热、文件预读分别记录，不包含下载时间
- 峰值 RSS 包含进程和音频数组，原生资源 high-water mark；Mac 统一内存上的 RSS 不等于完整 GPU 显存占用

## 指标

- 中文微平均 CER、混读中文按字英文按词 MER、英文 WER，按组报告，不把三个不同单位混成总准确率
- 规范化固定为 NFKC、小写、繁转简、中文数字转阿拉伯数字、忽略标点；保留未做繁简/数字转换的原始分数以及原始输出
- 不把同音人名一概判对；人工业务容忍与标准字符差异分开解读
- 100 条全量识别时间、RTF、实时倍速、单条 P50/P95、20 条测速三轮中位数、加载/预热、峰值 RSS
- 失败/空输出、三条静音是否产生文字、重复测速的文本稳定性
- 不声称 CER 能完整判断语义正确，也不以小差异给出普遍质量排名

## 已发现的历史问题

旧 faster-whisper large/turbo 在中止时只有配置文件和 `.incomplete` 权重，完整 model.bin 尚未到位；旧报告的 2–3 分钟探针不能作为纯推理耗时，本轮先下载/校验再离线测量

## 复现入口

```sh
uv sync --extra benchmark
uv run --extra benchmark python scripts/prepare_fair_stt.py
mkdir -p .temp/files
clang++ -std=c++17 -dynamiclib scripts/benchmark_whisper.cpp -o .temp/files/benchmark-whisper.dylib -I/opt/homebrew/include -L/opt/homebrew/lib -lwhisper -lggml
uv run --extra benchmark python scripts/run_fair_stt.py
uv run --extra benchmark python scripts/fair_stt_report.py
```

采集脚本使用当前 Viewer，并保存原始文件哈希；复现已有结果应使用冻结文件，不重新采集后冒称同一测试集。模型路径及版本会逐配置记录，外部库 whisper.cpp 本机为 1.8.4

## 本轮执行修正

- Metal base/small/Q5 首次在 163 次识别完成后的进程清理阶段触发 GGML 资源断言，原记录归档 `.temp/files/fair-metal-cleanup-failed/`
- worker 增加显式 `whisper_free`，只影响计时完成后的资源释放；全部 Metal 已验证正常退出，三组受影响配置已完整补跑并进入正式汇总
- 断点续跑和汇总均同时要求 info.complete 与进程 exit_code=0，避免把收尾失败当成完整通过
