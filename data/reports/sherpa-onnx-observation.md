# SenseVoice + sherpa-onnx 首轮对照

日期：2026-10-29

## 结论

已接入并实测 5 条中文 + 3 条英文短样本。5 条中文输出与本轮重跑的 FunASR 完全一致，当前样本上没有发现新增中文错字；英文专名和个别词存在差异。这个结果只适用于当前短读稿样本，不证明长音频、混读或噪声效果相同

## 本机结果

硬件：Apple M4 Max，64 GiB 内存；macOS 26.3 / arm64。每种方案在独立进程运行，模型只加载一次，音频合计 58.048 秒；耗时不含模型下载

| 指标 | FunASR / SenseVoiceSmall | sherpa-onnx / SenseVoice INT8 |
|---|---:|---:|
| 包版本 | 1.3.1  | 2.0.1  |
| 加载及初始化 | 13.641 秒 | 0.543 秒 |
| 8 条识别累计 | 5.792 秒 | 0.644 秒 |
| 进程峰值 RSS | 3119.891 MiB | 946.281 MiB |
| 5 条中文平均 CER | 0.030  | 0.030  |

注意：这是一次探索性运行，不是受控吞吐基准。FunASR 使用原有 PyTorch + FSMN-VAD 流水线，sherpa 使用 INT8 / CPU / 4 线程、不带 VAD，两者默认线程策略和预处理也不同。RSS 是整个进程的历史峰值，包含库和模型；加载耗时还受导入、缓存检查影响。不能将差值全部归因于后端。两者都开启 ITN；CER 去标点但未统一“九零”和“90”，3% 不等于纯语义错字率

## 性能归因补测（2026-10-29）

原首轮计时口径不完全相同：FunASR 的 model.generate 包含文件读取和 VAD，sherpa 的计时从文件读入、混音后开始。因此原 5.792 / 0.644 秒不能解释为纯后端约 9 倍加速

补测统一 8 条预先读入的 float32 音频、4 CPU 线程、无 VAD；每个方案独立进程，加载一次，先预热一条，再重复完整批次 3 次。FunASR 模型实际 dtype 为 torch.float32

| 指标 | FunASR FP32，无 VAD | sherpa-onnx INT8 |
|---|---:|---:|
| 三轮识别秒数 | 4.478 / 4.334 / 4.510 | 0.651 / 0.640 / 0.639 |
| 中位数 | 4.478 秒 | 0.640 秒 |
| 进程峰值 RSS | 3119.78 MiB | 979.66 MiB |

统一上述条件后，新组合在此批次仍约快 7 倍。去掉 VAD 后 FunASR 的峰值 RSS 仍约 3.05 GiB，不能把峰值差主要归因于额外 VAD 模型。权重量化（原权重约 893 MiB vs INT8 228 MiB）、运行库、内存分配和执行优化共同构成合理解释；没有单独测 ONNX FP32，所以尚不能量化拆分“量化”和“后端优化”的贡献。峰值 RSS 包括初始化临时内存，不能当作稳态模型占用

补测脚本：`.temp/scripts/compare-stt-core.py`；本地数据：`data/outputs/stt-comparison/core-funasr.json` 与 `core-sherpa.json`。英文第一条在去掉 VAD 后 FunASR 也变为 Quier，说明原英文差异并非全部由量化导致

## 逐条输出

| 样本 | 参考文本 | FunASR | sherpa-onnx |
|---|---|---|---|
| en-clean-001 | MISTER QUILTER IS THE APOSTLE OF THE MIDDLE CLASSES AND WE ARE GLAD TO WELCOME HIS GOSPEL | Mr. Quiler is the apostle of the middle classes, and we are glad to welcome his gospel.😊 | Mr. Quier is the apostle of the middle classes, and we are glad to welcome his gospel. |
| en-clean-002 | NOR IS MISTER QUILTER'S MANNER LESS INTERESTING THAN HIS MATTER | Nor is Mr. Quilter's manner less interesting than his matter. | Nor is Mr. Quiter's manner less interesting than his matter. |
| en-clean-003 | HE TELLS US THAT AT THIS FESTIVE SEASON OF THE YEAR WITH CHRISTMAS AND ROAST BEEF LOOMING BEFORE US SIMILES DRAWN FROM EATING AND ITS RESULTS OCCUR MOST READILY TO THE MIND | He tells us that at this festive season of the year, with Christmas and roast beef looming before us, siimmiles drawn from eating and its results occur most readily to the mind.😊 | He tells us that at this festive season of the year, with Christmas and roast beef looming before us, similes drawn from eating and its results occur most readily to the mind. |
| zh-clean-001 | 该网站根据雇员的反馈 | 该网站根据雇员的反馈。 | 该网站根据雇员的反馈。 |
| zh-clean-002 | 谷歌不仅会以优厚薪酬招募顶尖人才 | 谷歌不仅会以优厚薪酬招募顶尖人才。 | 谷歌不仅会以优厚薪酬招募顶尖人才。 |
| zh-clean-003 | 谷歌的福利待遇他家基本都有 | 谷歌的福利待遇，他家基本都有。 | 谷歌的福利待遇，他家基本都有。 |
| zh-clean-004 | 其在村西旁花费万元建起一名叫清明堂的家庙 | 其在村西旁花费万元，建起一名叫清明堂的家庙。 | 其在村西旁花费万元，建起一名叫清明堂的家庙。 |
| zh-clean-005 | 有着较为丰富志愿服务经历的九零后吴雯的话 | 有着较为丰富志愿服务经历的90后吴文的话。 | 有着较为丰富志愿服务经历的90后吴文的话。 |

中文共同错误：`吴雯` → `吴文`；`九零后` → `90后` 是数字格式转换。英文第一条人名 FunASR 为 Quiler、sherpa 为 Quier，第二条 sherpa 为 Quiter；第三条 sherpa 的 similes 比本轮 FunASR 的 siimmiles 更接近参考文本。不据此推断英文总体质量

## 时间戳与边界

8 条结果均返回 token timestamps，检查了 token 数量一致、时间单调、不超出音频时长。durations 为空，尚未人工对齐验证；它们是时间点，不能冒充准确的起止区间。适配层在 JSON 的 metadata.raw_result 中保留原始字段，SRT 暂仍整段输出

输入限制：非空、16 kHz、<=30 秒；多声道均值混音。尚未接入 VAD、长音频切分、词句对齐或说话人分离。模型可离线使用，已通过 HF_HUB_OFFLINE=1 的 CLI 验证

## 模型与位置

- sherpa-onnx：2.0.1；Python 依赖由项目 uv.lock 管理
- 模型仓库：csukuangfj/sherpa-onnx-sense-voice-zh-en-ja-ko-yue-2024-07-17
- 固定 revision：2365baeacb507f821a0c8120fcee3d484dba7a07
- 权重：model.int8.onnx，239233841 字节，约 228.15 MiB
- SHA256：c71f0ce00bec95b07744e116345e33d8cbbe08cef896382cf907bf4b51a2cd51，下载后已验证
- 缓存：~/.cache/huggingface/hub/models--csukuangfj--sherpa-onnx-sense-voice-zh-en-ja-ko-yue-2024-07-17/
- 仅下载权重、tokens.txt 和 LICENSE；没有在项目中复制模型
- 下载时 HF 客户端遇到 TLS 中断，最终以 curl 分块补齐同一缓存，核对 HF x-linked-etag 后原子归位；临时分块已清理，没有永久修改代理配置

## 复现

```bash
uv sync
uv run ai-voice transcribe --engine sherpa-onnx data/input/zh-clean-001.wav
uv run python scripts/benchmark_stt.py --engine sensevoice
uv run python scripts/benchmark_stt.py --engine sherpa-onnx
uv run python -m unittest discover -s tests -v
```

普通结果：data/outputs/sherpa-onnx/sensevoice-int8-2024-07-17/

本轮机器对照：data/outputs/stt-comparison/{engine}/{model}/benchmark.json，以及逐条 txt/json/srt；这些文件均被 Git 忽略，只有本精简报告进入版本管理

## 后续

先增加一段真实中文或中英混读录音，验证 INT8 转换后的文字稳定性，再设计 VAD 分段和字幕边界；目前无须替换现有 FunASR

## 官方依据

- [预训练模型和 token 时间戳示例](https://k2-fsa.github.io/sherpa/onnx/sense-voice/pretrained.html)
- [Python 安装](https://k2-fsa.github.io/sherpa/onnx/python/install.html)
- [固定模型版本](https://huggingface.co/csukuangfj/sherpa-onnx-sense-voice-zh-en-ja-ko-yue-2024-07-17/tree/2365baeacb507f821a0c8120fcee3d484dba7a07)
