# Paraformer 与 Fun-ASR-Nano 本机实测

日期：2026-10-29

## 结论

两个方案均已在 M4 Max / 64 GiB / macOS 26.3 上完成 5 条中文 + 3 条英文，共 58.048 秒短音频。没有出现内存不足。新增 CLI 引擎为 paraformer 和 fun-asr-nano，原有 SenseVoice、sherpa-onnx 仍保留

中文：两者前 4 条内容正确，第 5 条都将“吴雯”写成“吴文”。与此前 SenseVoice 相比没有新增语义上的中文优势；两者保留“九零后”，SenseVoice 输出“90后”，因此当前 CER 1% vs 3% 的差异主要是数字形式，并非更懂中文

英文：Nano 第一条正确输出 Quilter，第三条正确输出 roast beef / similes，但第二条把 matter 写为 madder；Paraformer 出现 clotter、rose beef、similies 等错误。这只是三条样本的观察

## 耗时与内存

| 指标 | Paraformer | Fun-ASR-Nano | SenseVoice / sherpa 旧轮参考 |
|---|---:|---:|---:|
| 识别累计（秒） | 4.195 | 8.267 | 0.644 |
| 加载及初始化（秒） | 3.180 | 12.613 | 0.543 |
| 峰值 RSS（MiB） | 2262.047 | 6245.438 | 946.281 |
| 中文 CER 均值 | 0.010 | 0.010 | 0.030 |

本轮两引擎顺序运行，每种单独进程、模型加载一次、CPU 4 线程、无 VAD、预读 16 kHz 单声道音频；启用时间戳输出。Paraformer 使用 FP32；Nano 编码器与 LLM 使用 FP32，max_length=256，自动语言，无热词。单轮测量不代表稳态吞吐，加载含库导入、缓存检查和 Nano 权重哈希验证。sherpa 一栏来自先前版本环境与单轮结果，只作参考。峰值 RSS 包含整个进程，不是模型稳态占用

## 输出逐条对照

| 样本 | 参考文本 | Paraformer | Fun-ASR-Nano |
|---|---|---|---|
| en-clean-001 | MISTER QUILTER IS THE APOSTLE OF THE MIDDLE CLASSES AND WE ARE GLAD TO WELCOME HIS GOSPEL | mister quilter is the epostal of the middle classes and we are glad to welcome his gospel | Mr Quilter is the apostle of the middle classes, and we are glad to welcome his gospel. |
| en-clean-002 | NOR IS MISTER QUILTER'S MANNER LESS INTERESTING THAN HIS MATTER | nor is mister clotter's manner less interesting than his matter | Nor is Mister Quilter's manner less interesting than his madder. |
| en-clean-003 | HE TELLS US THAT AT THIS FESTIVE SEASON OF THE YEAR WITH CHRISTMAS AND ROAST BEEF LOOMING BEFORE US SIMILES DRAWN FROM EATING AND ITS RESULTS OCCUR MOST READILY TO THE MIND | he tells us that at this festive season of the year with christmas and rose beef looming before us similies drawn from eating and its results occur most readily to the mind | He tells us that at this festive season of the year, with Christmas and roast beef looming before us, similes drawn from eating and its results occur most readily to the mind. |
| zh-clean-001 | 该网站根据雇员的反馈 | 该网站根据雇员的反馈 | 该网站根据雇员的反馈。 |
| zh-clean-002 | 谷歌不仅会以优厚薪酬招募顶尖人才 | 谷歌不仅会以优厚薪酬招募顶尖人才 | 谷歌不仅会以优厚薪酬招募顶尖人才。 |
| zh-clean-003 | 谷歌的福利待遇他家基本都有 | 谷歌的福利待遇他家基本都有 | 谷歌的福利待遇，他家基本都有。 |
| zh-clean-004 | 其在村西旁花费万元建起一名叫清明堂的家庙 | 其在村西旁花费万元建起一名叫清明堂的家庙 | 其在村西旁花费万元建起一名叫清明堂的家庙。 |
| zh-clean-005 | 有着较为丰富志愿服务经历的九零后吴雯的话 | 有着较为丰富志愿服务经历的九零后吴文的话 | 有着较为丰富志愿服务经历的九零后吴文的话。 |

Paraformer 原始中文输出带字间空格，适配层仅去掉汉字之间的空格，保留英文词间空格；未经清理的 text 和对应 timestamp 在 metadata.raw_result 中保留，不以清理后字符串下标强行匹配时间戳。未额外加载标点模型

## 时间戳验收

- Paraformer：8 条都有 timestamp，单位毫秒，字/词起止区间；顺序单调，但 4 条存在越界。示例 en-clean-001、zh-clean-001 的首区间从 -90 ms 开始；en-clean-002 末区间到 4859 ms，音频为 4815 ms；en-clean-003 到 12540 ms，音频为 12485 ms
- Nano：本次 ModelScope 完整 checkpoint 返回 timestamps / ctc_timestamps，单位秒，包含 token、start_time、end_time；8 条都有结果，顺序单调。en-clean-001 末尾到 5.88 秒，音频为 5.855 秒
- 以上是结构检查，不是人工声学对齐验证。当前 SRT 仍整段输出；原始越界值如实保存，未伪装成准确逐句字幕
- 两者输入暂限非空、16 kHz、<=30 秒。长音频、混读、噪声、说话人分离、热词效果均未覆盖

## 模型来源与缓存

### Paraformer

- Hugging Face：funasr/paraformer-zh
- 固定仓库 revision：d7811ee3ac581fbcfdeb37c98c6ba674028433dc
- 权重 880502012 字节，约 839.71 MiB
- SHA256：5bba782a5e9196166233b9ab12ba04cadff9ef9212b4ff6153ed9290ff679025
- 大权重通过官方 ModelScope 通道取得，SHA256 与该 Hugging Face revision 完全一致；配套文件取自固定 HF revision
- 固定缓存：~/.cache/huggingface/hub/models--funasr--paraformer-zh/

### Fun-ASR-Nano

- 实际使用 ModelScope：FunAudioLLM/Fun-ASR-Nano-2512
- 取样分支 master；ModelScope 的 snapshot API 不接受此次文件提交号作为仓库 revision，因此以权重 SHA256 固定版本，改变后加载器会报错
- 权重文件提交：db823224e5c2510001b4a3d3ed97f430bd52ac88
- 权重 2127426538 字节，约 2028.87 MiB
- SHA256：81fec8616083c69377f3ceef36aba3655660ee0ca69a5d4a1e9810cd340ca499
- 固定缓存：~/.cache/modelscope/hub/models/FunAudioLLM/Fun-ASR-Nano-2512/
- 该权重与 HF 当时的 1971149431 字节版本不同，没有混用。曾下载到 HF 临时位置的完整文件已核对 ModelScope SHA256，并通过 ModelScope 缓存 API 移入正确缓存，没有保留第二份权重
- 加载日志确认所有权重键匹配，CTC 时间戳实际可用；这不代表其他 Nano checkpoint 或 Transformers 原生路径也自动有同样能力

## 依赖与兼容处理

FunASR 从 1.3.1 更新至锁定的 1.4.17，引入其要求的 Transformers 5.22.0 等依赖，uv.lock 已更新。Nano 使用已安装的 FunASR 内置实现，未开启远程代码执行。初次尝试 numpy 波形遇到输入类型错误，已根据当前 Nano 实现改传预加载的 torch.Tensor；Paraformer 仍传 numpy

已有 SenseVoice 和 sherpa-onnx 的中文 CLI 回归结果保持“该网站根据雇员的反馈”。4 项适配测试通过，检查了显示文本与原始对齐数据的分离、空结果、非法音频及输出格式

## 复现

```bash
uv sync
uv run ai-voice transcribe --engine paraformer data/input/zh-clean-001.wav
uv run ai-voice transcribe --engine fun-asr-nano data/input/zh-clean-001.wav
uv run python scripts/benchmark_stt.py --engine paraformer
uv run python scripts/benchmark_stt.py --engine fun-asr-nano
uv run python -m unittest discover -s tests -v
```

普通产物：data/outputs/{engine}/{model}/；本轮对照产物：data/outputs/stt-comparison/{engine}/{model}/。模型、音频、逐条 JSON/TXT/SRT 均不进入 Git，本报告保留必要结果与来源

## 后续建议

日常短音频继续保留 SenseVoice INT8 速度基线；字幕时间边界可以用 Paraformer / Nano 作为对照，但先修正越界、分句并人工校验。Nano 的额外资源开销在当前机器可接受，是否值得默认使用还需真实口语、方言和混读样本验证

## 来源

- [Paraformer 模型](https://huggingface.co/funasr/paraformer-zh)
- [Nano ModelScope 模型](https://modelscope.cn/models/FunAudioLLM/Fun-ASR-Nano-2512)
- [Nano Hugging Face 模型](https://huggingface.co/FunAudioLLM/Fun-ASR-Nano-2512)
- [FunASR 官方实现](https://github.com/modelscope/FunASR)
