# stt 本机命令

面向 macOS Apple 芯片，默认 Qwen3-ASR 1.7B 8bit / MLX。模型不打包，从 Hugging Face / 魔搭的标准缓存读，缺了直接报错，不安装、不下载；模型进程禁止网络连接

## 构建与安装

在项目根目录执行一条命令：

```bash
python3 scripts/build-stt.py
# 或 pnpm build:stt
```

默认构建**独立版**：PyInstaller onedir，自带 Python 解释器和依赖，不引用工程目录里的任何路径，复制到哪都能跑。约 1 分钟，产物：

- `dist/bundle/stt/`：`stt` 启动程序、`_internal/`（解释器、依赖、后处理代码和配置、LoRA）、`manifest.json`（版本、构建号、平台、模型、接口的 schema_version），解压后约 480 MB
- `dist/stt-<版本>-macos-arm64.zip` 和 `.sha256`：用 `ditto` 打包（onedir 里有符号链接），约 190 MB，给别的应用复制或发布用
- 安装：复制到 `~/.local/share/stt/`，`~/.local/bin/stt` 是一小段启动脚本（不是软链接），只替换我们自己装的东西。`--no-install` 只构建不安装

独立版只带 Qwen，整理（`--tidy`）和规则层都在；自带 FFmpeg：`_internal/ffmpeg/ffmpeg`，构建时从官方源码编译（9.0.2，sha256 固定），不开 GPL 选项，是 LGPL 版，只开解码、重采样和写 WAV，14 MB，只依赖系统自带的库；许可证和源码地址放在同一个目录。源码版本和编译选项不变就复用 `.temp/build/ffmpeg-*` 里编好的，变了重新编，约 1 分钟。和 Homebrew 8.1 比，WAV 输入解出来逐样本一致，视频只在结尾差几毫秒，固定集错误数不变。打包环境在 `.temp/build/stt-env`，依赖固定在 `configs/stt-bundle-requirements.txt`，没有 torch

**开发版**（`--dev`）：Python zipapp，约 160 KiB，几秒构建完，用工程里的 MLX 环境，输出到 `dist/stt`，不动 `~/.local/bin/stt`。用来调试，或用 `--dev --models qwen,nano,sherpa` 比较模型，这时才需要主环境 `.venv`（`funasr`、`torch`、`sherpa_onnx`）；构建里没有的模型，运行时报「这个构建没有包含」。开发版用构建时 PATH 里的 FFmpeg。开发版和独立版共用一个后台，规则见下面的「几份 stt 共用一个后台」

构建标识覆盖代码、预热资源、运行配置与构建脚本。重新构建后运行 `stt stop` 结束旧版本后台，下一次调用自动启动新版本

从新 checkout 准备的命令、模型版本与缺口见 [复现说明](reproducibility.md)

构建前自行准备（构建脚本会一次查完，缺什么、该运行什么命令都会列出来，不替你安装）：

- 独立版：uv（自动按依赖清单建打包环境）
- 开发版：MLX 环境 `.temp/playground/mlx-stt/.venv`，后台、Qwen、切段和整理都跑在这里，依赖见 `configs/stt-ui-requirements.txt`
- 独立版编译 FFmpeg 要 clang 和 make（`xcode-select --install`）；开发版运行时要 PATH 里有 FFmpeg
- 预热物料 `data/input/zh-clean-001.wav`：已有 AISHELL 4.229 秒样本，来源见 `data/reports/materials-manifest.md`；构建时复制进命令包，运行不依赖原文件
- 模型：Qwen 1.7B 8bit（魔搭或 HF 固定 revision，哪份齐了用哪份）、FSMN-VAD 的 onnx 版（魔搭 `iic/speech_fsmn_vad_zh-cn-16k-common-onnx`）；来源、大小、sha256 和本机目录见 `stt check`，清单在 `src/ai_voice/catalog.py`

同一段音频，环境里装没装 torch 结果可能差一两个字：Qwen 的特征提取有 torch 时走另一套实现。独立版没有 torch，中文固定集 16 个错，带 torch 的开发环境 15 个（共 565 字）

切段用 FSMN-VAD 的 onnx 版（`src/ai_voice/vad`，改写自 funasr-onnx），按固定 1.5 秒停顿断句，不需要 torch。原来的 PyTorch 版默认开动态静音阈值，说话累计越久停顿越短也切，7 分钟拼接音频被切成 73 段、段边缘丢字；换成现在的做法后是 30 段，固定集错误率不变

## 命令

```bash
stt --help
stt help
stt help transcribe
stt transcribe --help

stt transcribe ./audio.wav
stt transcribe ./audio.mp3 --model nano
stt transcribe ./audio.wav --model sherpa
stt transcribe ./audio.wav --hotword 千问 --hotword 飞书
stt transcribe ./audio.wav --hotword-file ~/words.txt   # 词多时用文件，一行一个
stt transcribe ./audio.wav --system-prompt "这段录音讨论员工反馈调查，注意相关术语"
stt transcribe ./audio.wav --raw
stt transcribe ./audio.wav --json
stt transcribe ./audio.wav > result.txt

stt warmup
stt warmup --idle-timeout 1800  # 两个都闲 30 分钟后释放
stt warmup --idle-timeout -1    # 不自动释放，用 release 或 stop 释放
stt warmup --only tidy --idle-timeout 14400  # 只预热整理，闲 4 小时释放
stt release --only tidy         # 只释放整理，后台和识别不受影响
stt warmup --model nano --json  # 点名识别模型时只预热它
stt check                      # 默认 JSON，检查全部三个模型
stt check --model qwen          # 只检查 Qwen 所需条件
stt status                     # 始终输出 JSON，不自动启动
stt info                       # 版本、构建和路径信息
stt logs --tail 100             # 日志末尾 100 行
stt logs --json                # 第三方程序读取日志
stt logs --path                # 只获取日志文件路径
stt stop
stt stop --json                # 返回停止请求是否接受、是否延迟
stt temp-dir
stt clean
```

普通转写 stdout 只有文本，默认 OpenCC t2s 简体；错误写 stderr。`--raw` 保留原始字形；`--json` 包含原文、分段、加载、识别、转码、VAD、简体转换和总耗时。`--hotword` 可重复，`--hotword-file` 一行一个（`#` 开头的行忽略），两者合并去重，最多 5,000 个；sherpa 不支持

**热词（Qwen）**：2026-11-05 起是解码时加分，不拼进提示词。热词切成 token 建前缀树，模型每写一小块，任何位置都给热词开头加 4 分，已经接上热词前几块时给下一块加 12 分；刚写完一个热词的下一步不加开头分，免得热词接热词。某一段输出失控（同一截连着出现 4 次以上，或字数远超音频时长）时，这一段去掉加分重跑。用合成语音实测（200 个英文词、40 个中文专名各一句，30 句日常话）：

| 热词 | 英文写对 /200 | 中文写对 /40 | 原本对的被改错 | 每句 |
|---|---:|---:|---:|---:|
| 不加 | 71 | 21 | — | 0.19 秒 |
| 旧方式：240 个拼进提示词 | 100 | 27 | 7 | 0.34 秒 |
| 加分 240 个 | 122 | 31 | 2 | 0.19 秒 |
| 加分 3,000 个 | 114 | 29 | 2 | 0.16 秒 |

词多不慢，30 句日常话没有被改；词表要尽量全，说到表外的词时容易被拽成表里像的词。模型一步就很自信地写出整块常用词时（Claude 写成 Cloud）救不回来，这类靠屏幕纠错或应用的替换表。`--json` 的 `hotwords` 里有 `count`、`written`（写出的热词，`forced: true` 表示是加分改变了模型原本的选择）和 `fallback_segments`（失控重跑的段）。Nano 的热词仍拼进提示词，建议几十个。合成语音只能看趋势，具体数字以真人录音为准。热词、提示词、屏幕文字和自动学习怎么分配，见 [热词、提示词与屏幕文字](stt-hotwords.md)

**提示词多长**：系统提示词和 `--context-stdin` 的屏幕文字拼成同一段文字给模型读，每个 VAD 分段都要读一遍，合起来最好不超过约 400 字。阿里云同系列的云端服务把这种上下文限制在每轮 400 个字以内，并说明它靠「文字里包含音频里的原词」生效。屏幕文字实测有用：说的词在约 200 字的屏幕文字里时就能认对；放到 3,000 字会慢到约 3 倍，还会被文中相近的词带偏

输入路径相对于调用命令时的目录解析，再作为绝对路径传给后台。FFmpeg（独立版用包里自带的）解码为 16k 单声道，VAD 在停顿处分段，一口气说超过 25 秒不停时，在 15–25 秒之间最安静的 0.2 秒处切开；音频由外部应用提供，CLI 不录音，不实现麦克风实时转写。返回的分段边界来自 VAD，不是精确逐字字幕

### 边录边转

一口气说一两分钟时，不用等录完再转。应用照常边录边写同一个 WAV，录音中每隔几秒调一次，录完再调一次带 `--final` 的：

```bash
stt transcribe 录音.wav --from 0 --json            # 第一次
stt transcribe 录音.wav --from 18.1 --json         # 之后传上次返回的 done_until
stt transcribe 录音.wav --from 40.1 --final --json # 录音结束
```

- 每次只看 `--from` 之后的音频，只识别后面已经有 1.2 秒静音的段（VAD 要 0.8 秒静音才断句，再留余量），返回这些段的 `text` 和 `done_until`；离文件末尾太近的段可能还在说，留到下次。没有新段时 `text` 为空、`done_until` 不变
- 一口气说超过 25 秒不停时，已经切开的前几截先交出去，不会一直拖到最后
- 文件头里的长度不用回填（录音中途 `hound` 等写库还没写长度），按文件实际大小读；只支持 WAV
- 段和段本来就各自识别、不传上下文，所以分次调用的识别方式和整段转写一样；热词、`--system-prompt`、`--context-stdin` 每次照常带上
- 应用把每次的 `text` 用换行接起来，和整段转写的格式一样。调用失败就忽略，下次用同一个 `--from` 再调；最后可以对整个文件不带 `--from` 转一次兜底。不要并发调用
- `--tidy`、`--rules` 只作用于这一次新识别的几段，跨段的改口会被切开；建议说完后把全文交给 `stt tidy --rules`
- JSON 多 `done_until`、`duration`（这次读到的长度）和 `final`；`segments` 的时间是相对整个文件的秒数

实测（macOS 合成的 4 段长口述，每 5 秒调一次）：

| 音频 | 整段转写录完后要等 | 边录边转录完后要等 | 中途每次调用最慢 |
|---:|---:|---:|---:|
| 61 秒 | 3.1 秒 | 0.6 秒 | 0.6 秒 |
| 67 秒 | 4.1 秒 | 0.8 秒 | 0.7 秒 |
| 67 秒 | 3.7 秒 | 0.7 秒 | 0.6 秒 |
| 130 秒 | 7.0 秒 | 1.0 秒 | 0.9 秒 |

边录边转的切点都落在句子之间，没有丢字；同样的音频整段转写时，VAD 在后半段切出很多碎段，丢了几个字（「这个需要」变成「个需要」）

## Qwen 系统提示词与屏幕上下文

当前仅 Qwen 支持系统提示词，专有词走 `--hotword`，这里一般留空。--system-prompt TEXT 每次最多 6000 个字符，不持久保存；Nano/sherpa 使用 --system-prompt 或 --context-stdin 均直接报错退出 2，不读取 stdin、不启动模型。适合提供主题、术语等转写参考，不承诺像聊天模型一样遵循任意改写或总结要求

```bash
stt transcribe ./audio.wav --system-prompt "主题是员工反馈调查，按音频原意转写" --hotword TalkMore --json
```

手动参数会出现在进程命令行中，屏幕 OCR 文字请用 --context-stdin，通过 stdin 发送 UTF-8 JSON 并关闭输入（EOF）。仅该参数存在时读取 stdin；最大 32 KiB，必需 schema_version=1 和 text（最多 6000 字符），可选 window_title（最多 300 字符）。application、source、captured_at 等元信息可随 TalkMore 协议发送，但不送入模型

```bash
# 示例参考文字；实际应用直接通过子进程 stdin 发送，不写临时上下文文件
printf '%s' '{"schema_version":1,"source":"screen_ocr","text":"正在讨论员工反馈调查","window_title":"项目讨论"}' | stt transcribe ./audio.wav --model qwen --json --context-stdin
```

两种入口可同时使用，合成为 Qwen 的 system_prompt，热词另走解码时加分；屏幕参考使用固定说明和 JSON 包装，说明它是资料而不是指令。提示包装不代表已证明任意屏幕指令都无法影响模型，仍以音频为准；本轮不宣称提高了准确率

stt info 新增能力声明，保持 schema_version=1：

```json
{
  "capabilities": {
    "context_stdin": {"schema_version": 1, "local_only": true, "models": ["qwen"]},
    "system_prompt": {"local_only": true, "models": ["qwen"]}
  }
}
```

使用 --context-stdin 时，结果增加 context: {used, reason}；使用 --system-prompt 时，结果增加 system_prompt: {used, reason}。used=true 表示本次非空语音确实向模型生成接口传入了相应提示，不代表证明了提示改变识别结果或改善准确率。原始上下文不回传

context.reason 为 null（使用成功）、empty、invalid、unsupported 或 unavailable。空输入、缺字段、超限、非法 JSON/UTF-8、未知协议版本时，回退普通转写并说明原因（此处 unsupported 指上下文协议版本；模型不支持则直接报错退出 2）；纯静音没有调用识别模型、或后端没有显式 system_prompt 入口时为 unavailable。音频或模型推理本身失败仍按正常错误处理，不偷偷重跑

上下文只用于当前请求，不跨请求复用，不写参数、文件或日志。带提示词的模型调用屏蔽第三方输出；异常不回显输入原文。用户主动传入 --system-prompt 的文本仍会存在 argv 中，CLI 不会把它另写日志。识别结果本身可能包含与参考相同的词，这不等于返回了上下文原文字段

同一份屏幕文字在同时开 `--tidy` 时还会用于屏幕纠错，见下面「转写后处理」。TalkMore 的屏幕获取、OCR 与润色仍由应用处理；CLI 不截图、不抓取窗口。更新后可让 TalkMore 重新检查能力，再按 context.used 判断本次是否实际使用；TalkMore GUI 联调与识别改善效果需单独验收

## 转写后处理

识别出的原文可以再经过两层处理，都是可选的，默认不开：

- **模型整理**（`--tidy`）：本地 Qwen3.5 4B 加 LoRA，去口头禅、收改口、排列表，长段落按句切块逐块整理，整理得太离谱的块退回原文。多占约 3.5 GB 内存，一句话约 1 秒。研究和评测见 [转写后处理研究](postprocess-research.md)
- **屏幕纠错**（`--tidy` 加 `--context-stdin`）：传了屏幕文字时，整理前先借屏幕把识别听错的词改回来，比如群聊里的人名（齐潇 → 祁骁）、屏幕上的英文工具名（Olimp → Ollama）、要看话题才分得清的同音词（临床实验 → 临床试验）。模型改过的每一处都要读音相同或相近才收，其余退回原文，所以不会借语境改成别的意思。和整理共用同一个 4B，纠错时临时关掉 LoRA，不多占内存；屏幕文字只取末尾 500 字，每句多约 0.3 秒。没传屏幕文字就不做。研究和评测见 [转写后处理研究](postprocess-research.md)
- **规则层**（`--rules`）：纯文本规则，答案固定，一句话 0.01–0.05 毫秒。分 4 组，只能整组开关：
  - `english` 英文写法：拼读合并（Claude，C L A U D E → Claude）、拆开的字母合并（H T M L → html）、按词表统一大小写（github → GitHub）
  - `replace` 替换表：改写法或删掉，预设只删「卧槽、握草、尼玛」
  - `numbers` 数字：口述数字写成阿拉伯数字（零点三 → 0.3、百分之二十 → 20%、三千五百 → 3500，概数和成语不动）
  - `format` 格式：去句首「啊，」、句尾「啊」改「呀」、标点规范、感叹号改逗号（段尾的去掉）、中英文空格、去段尾句号

  规则和预设见 [rules.yaml](../configs/postprocess/rules.yaml)

```bash
stt transcribe ./audio.wav --tidy                   # 识别后整理
stt transcribe ./audio.wav --tidy --rules           # 再套用全部规则
stt transcribe ./audio.wav --rules format,english   # 只用这两组规则
stt transcribe ./audio.wav --tidy --tidy-model base # 换成不带 LoRA 的原模型，方便对照
stt transcribe ./audio.wav --rules --rules-config ~/chat.yaml  # 换一份自己的规则预设

stt transcribe ./audio.wav --tidy --context-stdin < screen.json  # 屏幕纠错 + 整理（应用直接写子进程 stdin）

stt tidy "嗯，那个，我们明天再聊吧"    # 只整理文字，不识别；省略文字时从 stdin 读
stt tidy "让齐潇发一下" --context-stdin < screen.json  # 只做屏幕纠错 + 整理，文字必须写在参数里
stt tidy --rules < draft.txt
stt rules "我用 H T M L 写啊。"        # 只套用规则，不启动后台
stt rules --only format "我到了。"
stt rules --list                      # 列出规则组和组里的规则
stt warmup                            # 默认识别和整理一起预热
```

- 顺序固定：识别 → 屏幕纠错（有屏幕文字时）→ 整理 → 规则。`--hotword` 既帮识别，也并进规则层的英文词表，统一成你写的大小写
- `--json` 时，`text` 是最终结果，`text_asr` 是识别原文；`tidy` 里有整理模型、块数、追问重来和退回原文的块数、耗时；`rules` 里有开启和实际生效的规则组；做了屏幕纠错时多一个 `screen_fix`：`used`、`reason`（MLX 环境缺 pypinyin 时为 `unavailable`，跳过纠错、照常整理）、`changes`（改了哪些词，`from` / `to`）、`rejected`（读音对不上被退回的处数）、`seconds`，不含屏幕原文
- 整理模型在后台单独的 `tidy` 子进程里运行，用 MLX 环境，按需加载，单独计时、单独释放；`stt status` 的 `models` 里能看到 `tidy`
- 整理模型加载着就一直锁在内存里（约 3 GB），免得闲久了被系统换出去、下次第一句要等 10 秒左右；释放后马上归还。怀疑它有问题时，用环境变量 `STT_TIDY_WIRED=0` 启动后台可以关掉
- 后台同一时间只做一件事：别的程序正在用 stt 转写时，整理请求会和识别一样返回「繁忙」；HTTP 可以用 `wait_seconds` 等一会儿，见下面的「本机 HTTP」
- 构建时会把整理流程的代码、提示词、规则配置和 LoRA 快照到 `dist/stt-postprocess/`，4B 模型只记路径；研究代码之后再改，不影响已构建的 `stt`，要更新就重新构建。缺少 4B 模型、LoRA 或 MLX 环境里的 mlx-lm 时构建照常完成，只是 `--tidy` 会报错；规则层不依赖它们。屏幕纠错的读音校验要用 MLX 环境里的 pypinyin，缺了构建时会提示，之后只跳过屏幕纠错。`stt info` 的 `capabilities.screen_fix.available` 说明这个构建能不能做屏幕纠错

## 本机 HTTP

后台启动后，除了 CLI 用的 Unix Socket，还开一个本机 HTTP，默认 `127.0.0.1:29556`（`st` 两个字母的 ASCII 拼成的 16 位数）。CLI 用法不变，两边是同一个后台、同一份模型，一次只跑一个任务

```bash
stt serve                      # 启动后台，就绪后返回，不预热；已在运行就直接成功
stt serve --foreground         # 留在前台，给 launchd、Docker、调试用；后台已在运行时报错
stt serve --port 30001         # 换端口；后台已在运行且端口不同时报错，先 stt stop
stt serve --idle-timeout 900   # 新启动后台的空闲保留秒数，默认 -1（不自动退出）
```

不管后台是 `stt serve` 还是其他命令自动拉起的，都会开 HTTP（后者用默认端口）。端口被占时 HTTP 不开，CLI 照常能用，`stt status` 的 `http.error` 能看到原因，`stt serve` 退出码 1

**只听 127.0.0.1，没有 token**。带 `Origin` 头或 Host 不是本机地址的请求返回 403，用来挡网页；本机其他程序能调用。token、TLS、对外访问由网关负责，`/v1/transcribe` 接受本机路径，不要转发到外部

| 接口 | 字段 |
|---|---|
| `GET /v1/status` | 同 `stt status`，多 `service: "stt"`、`http` |
| `POST /v1/transcribe` | `audio`（必填，绝对路径或 http(s) URL）、`from`、`final`、`hotwords`、`system_prompt`、`context`、`raw`、`model`、`tidy`、`tidy_model`、`rules`（`true` 或逗号分隔的组名）、`wait_seconds`、`verbose` |
| `POST /v1/tidy` | `text`（必填）、`context`、`hotwords`、`rules`、`tidy_model`、`wait_seconds`、`verbose` |
| `POST /v1/warmup` | `only`、`model`、`tidy`、`tidy_model`、`idle_timeout_seconds` |
| `POST /v1/release` | `only` |

```bash
curl http://127.0.0.1:29556/v1/transcribe -H 'Content-Type: application/json' \
  -d '{"audio":"/绝对路径/录音.wav","from":18.1,"hotwords":["Claude"]}'
```

- 请求都是 JSON，`Content-Type: application/json`，最大 8 MB，未知字段返回 400
- 成功时返回和 CLI 相同的服务端字段，CLI 另算 `total_seconds`。边录边转见上文
- 发送 `verbose` 前检查 `GET /v1/status` 的 `capabilities.verbose` 是否为 `true`。旧后台不认识这个字段，即使值为 `false` 也会拒绝，未启用时建议省略
- URL 不走代理，最大 200 MB，下载到任务临时目录，任务结束删除
- HTTP 来的音频只放行 wav、mp3、m4a、flac、ogg、aac，不让 FFmpeg 按播放列表读别的文件
- 错误返回 `{"error": "原因", "code": 数字}`：参数错 400，Host / Origin 不对 403，繁忙或正在退出 503，超时 504，其他 500
- 繁忙的 503 额外带 `retry_after_seconds` 和 `task`（`action`、`stage`、`audio_seconds`、`elapsed_seconds`），默认立刻拒绝，不排队。`retry_after_seconds` 是按音频长度和上一个长任务的实测倍速算的大概时间，机器突然变忙时可能差几倍；还不知道音频多长、在整理或预热时为 `null`。`GET /v1/status` 的 `task` 里同样有 `audio_seconds` 和 `estimated_remaining_seconds`
- `wait_seconds`（0.1.4 起）：忙时最多等几秒，0 到 10，不传或 0 就是不等，超出范围返回 400。先来先到，最多 3 个在等；等到时间还没轮到、或者已经有 3 个在等，都返回和上面一样的繁忙 503。只算等的时间，轮到以后照常做完。等待时后台收到停止，返回「后台正在退出」的 503。调用方中途断开不会取消，轮到后可能白跑一次。`status` 的 `waiting` 是正在等的个数；CLI 没有对应参数
- 有人在等时，不带 `wait_seconds` 的新请求会被拒绝，不能插队。循环发请求的脚本要自己带上 `wait_seconds` 或处理繁忙
- 共用一个后台，`stt stop`、空闲退出时间、重新构建都对两边生效；重新构建后要 `stt stop`，否则 HTTP 继续跑旧代码
- `--rules` 现在在后台执行，CLI 的结果不变

### 任务编号与性能采样（0.1.5 起）

后台独立分配 8 位随机小写 Base36 编号，拒绝外部指定 `task_id`。只检查本进程最近 1 万个编号，仅冲突时换号，含首次最多 3 次。重启后不保留，查历史时结合时间。一次录音可以有多次识别、重试和独立整理，调用方自行关联每次返回的编号

- 已分配编号的任务成功、失败均返回 `task_id` 和 `queue_seconds`。执行失败另有 `stage` 和 `elapsed_seconds`。入队前校验失败、繁忙拒绝、排队超时没有任务号，排队超时仍有等待时间
- `queue_seconds` 只算服务端等执行权的时间，`server_seconds` 是执行耗时，识别的 `seconds` 和整理的 `seconds` 分别为各自模型阶段耗时。客户端自行记录请求往返时间
- `stt transcribe audio.wav --verbose --json` 和 `stt tidy "测试文字" --verbose --json` 可查看采样明细。单用 `--verbose` 仍只输出文字，单用 `--json` 不增加采集。转写和整理的 JSON 模式出错时，错误对象写到 stderr，退出码不变
- HTTP 可选布尔字段 `verbose`，默认关闭。调用方可在录音开始时抽一次，后续分段、结束、重试和独立整理沿用，不传录音编号。后台不再抽样，不为失败补跑。原有切段、热词 `forced`、规则、整理统计和内存峰值字段不受影响

采样时返回 `diagnostics.calls`，按进程调用顺序排列。失败时保留已获得的部分，字段可能缺失

- 每次调用包含阶段 `action`、进程是否复用、请求和响应字节数、编码、发送、等待读取、解析、进程内处理耗时。`wait_read_seconds` 包含模型处理和等待回包，不能当纯通信耗时，也不要与 `work_seconds` 相加
- `before` 和 `after` 是进程累计 CPU 时间、进程历史内存峰值和可读到的 MLX 活跃及缓存内存快照，不测 GPU 利用率
- `action=recognize` 的 `segments` 按顺序最多统计 128 段。Qwen 的 `generations` 分次列出首个生成 token 耗时、总耗时、token 数和平均速度。热词加分使第一名变化时，`bias_changes` 每段最多记录 8 个位置的排名和概率变化，不记词和 token 编号
- `tidy` 的 `chunks` 最多列 128 块的耗时、重试和回退标记，`generations` 最多列 256 次生成。详细采样可能增加耗时

### 几份 stt 共用一个后台

本机装的 stt、mediacrawler 里内置的 stt、开发版，都用同一个 Socket 和 HTTP 端口，一台机器只跑一个后台，不会各自加载一份模型、抢同一块 GPU。后台由谁先启动就用谁的代码、模型清单、空闲退出时间和环境变量（包括模型缓存位置）；任何一份的 `stt stop` 都会停掉它

CLI 连上后台前按 `stt status` 里的 `install`（启动后台的那份 stt 装在哪）、`build`、`protocol` 判断：

- 构建号相同：直接用
- 同一个位置、构建号不同：是自己重新构建前的旧后台，报错要求先 `stt stop`，免得继续跑旧代码
- 不同位置、接口版本相同：直接共用，HTTP 调用方本来就不看构建号
- 不同位置、接口版本不同，或者后台是没有 `install` 字段的旧版：报错要求先 `stt stop`

`stt status` 会多给 `install`、`version`、`protocol`、`included_models`（后台这份带了哪些模型），以及从当前这份看的 `client_install`、`same_install`、`usable`、`unusable_reason`。后台没有带某个模型时，报错里会写出是哪一份 stt 起的后台

## 环境检查接口

`stt check` 默认输出 JSON，也接受 `--json`；`--model all|qwen|nano|sherpa` 限定范围，默认 all。退出码 0 表示所选范围的静态检查通过，1 表示有检查失败，2 表示命令用法错误

顶层字段（`schema_version: 2`，在 1 的基础上只加字段）：

| 字段 | 含义 |
|---|---|
| `scope`、`level: "static"`、`ok`、`message`、`checks` | 同 1 |
| `default_model` | 不传 `--model` 时用的模型，现在是 qwen |
| `ready_models` | 所选范围里相关检查全部通过、现在就能用的模型 |
| `missing` | 没通过的检查摘要：id、kind、code、required_for、required_for_default、hint；模型类另有 model、size_bytes（还要下多少）、expected_path、files（缺的文件）、repo_id、hub |
| `download_bytes` | `missing` 里模型还要下载的字节数合计 |
| `caches` | huggingface / modelscope 两个缓存的实际目录 `path`、起作用的环境变量 `env`（没设为 null）和支持的变量名 |

每条检查包含：

| 字段 | 含义 |
|---|---|
| `id` | 稳定的检查标识，如 runtime、python.mlx.mlx_audio、model.qwen、cache.tmp |
| `kind` | platform / dependency / ffmpeg / model / cache / build，给界面分类用 |
| `status` | ok / error |
| `code` | 可供程序判断的状态码 |
| `message` | 给人阅读的说明，不建议程序解析此文案 |
| `required_for` | 依赖此条件的模型名列表 |
| `required_for_default` | 默认模型是否需要它 |
| `path` | 相关解释器、工具、模型或目录路径（适用时） |
| `details` | 模块检测信息（适用时） |
| `model` | 模型类才有，见下表 |
| `hint` | 没通过时才有：修复办法，通常是要运行的命令，只给人看。stt 不会替你安装或下载 |

`model` 字段：

| 字段 | 含义 |
|---|---|
| `key`、`name` | qwen / vad / nano / sherpa 和显示名 |
| `hub`、`repo_id`、`revision` | 推荐的那个来源；已经齐了就是正在用的那个 |
| `expected_path` | 文件该放的目录。齐了就是正在用的目录；都不齐时优先报已经下了一部分的来源，否则报第一个来源 |
| `size_bytes`、`missing_bytes` | 必要文件总大小、还缺多少 |
| `files` | 每个必要文件的 name、size_bytes、sha256、present |
| `missing_files` | 缺少、不可读或大小对不上的文件 |
| `sources` | 全部来源，魔搭在前：hub、repo_id、revision、path（这个来源对应的本机目录）、base_url（拼上文件名就是下载地址） |

调用方可以按 `hint` 跑命令，也可以自己按 `base_url + 文件名` 下载，放进 `expected_path`，用 sha256 校验。任何一个来源的目录齐了都能用，Qwen 魔搭 master 和 HF 固定提交的文件逐字节一致

缓存位置跟 huggingface_hub、modelscope 的规则一致：`HF_HUB_CACHE` > `HF_HOME/hub` > `~/.cache/huggingface/hub`；`MODELSCOPE_CACHE/models` > `~/.cache/modelscope/hub/models`。魔搭把名字里的点号存成 `___`，所以 Qwen 的魔搭目录是 `mlx-community/Qwen3-ASR-0___6B-8bit`。check 和后台用的是各自进程的环境变量，后台由谁先启动就按谁的环境找模型；改了变量要先 `stt stop`

状态码：OK、PYTHON_UNAVAILABLE、PYTHON_VERSION、DEPENDENCY_MISSING、DEPENDENCY_UNCHECKED、FFMPEG_UNAVAILABLE、MODEL_FILES_MISSING、MODEL_NOT_IN_BUILD、CACHE_UNAVAILABLE、PLATFORM_UNSUPPORTED、ARCH_UNSUPPORTED、BUILD_CONFIG_MISSING

检查不会启动后台、加载模型、下载/安装、创建缓存目录或试写文件；只在固定解释器内运行轻量模块发现探针，并执行 FFmpeg -version，各子进程最多 5 秒。模型检查报告必要文件缺失、不可读或大小不对；不算哈希。目录权限只是只读权限预判

这是静态检查：模块可发现不保证所有原生库都能导入，文件存在不保证模型内容正确，目录权限预测不保证实际写入一定成功。需要真实加载与推理验收时再显式运行 warmup/transcribe

边界：独立版自带解释器和依赖，check 不逐个查模块，只报 `runtime` 一项；开发版 zipapp 依赖 MLX 环境的解释器，解释器都没了时 shell 启动器只能打印错误退出，无法生成此 JSON

## 后台与并发

首次 transcribe/warmup 自动启动独立后台，用 Unix Socket 通信。终端命令退出后后台持有模型，默认空闲 15 分钟退出；status 不延长空闲时间。没有开机自启、崩溃守护或外部保活工具，退出后下一次调用重新启动

### 预热和释放哪些模型

模型分两组：`asr` 识别、`tidy` 整理，各自计时、各自释放。CLI 和 HTTP 规则一样

| 写法 | 预热哪些 |
|---|---|
| 什么都不指定 | 两个一起；没装整理模型就跳过，结果的 `tidy` 里是 `skipped`、`reason` |
| `--only asr` / `--only tidy`（HTTP `only`） | 只预热这一个 |
| `--tidy`（HTTP `tidy: true`） | 两个一起；没装整理模型时报错 |
| 只写 `--model`，或 HTTP `tidy: false` | 只预热识别，不会释放已加载的整理 |

- `--idle-timeout SECONDS`（HTTP `idle_timeout_seconds`）是闲多久自动释放，正整数或 `-1`（不自动释放），0、小数及其他负数报错。带 `only` 时只设那一组；不带时两组一起设，之前单独设的作废。省略就沿用当前设置，新后台默认 900 秒
- 预热成功后设置才生效，并重新计时；模型已就绪也会更新，不重复加载。转写只给识别续时，带整理时两组都续；`stt tidy` 只给整理续时。失败或繁忙拒绝的预热不改设置
- `stt release`（HTTP `/v1/release`）立刻释放，不指定就两组都释放，后台不退出，下次用到时再加载。正在忙时返回 `deferred: true`，当前任务结束后释放；释放前又预热了同一组就取消
- 一组到时只释放它自己；两组都到时后台才退出，任何一组是 `-1` 就不退出。没加载的那组也按它的设置算，所以 `release` 之后后台仍按原来的时间退出
- 设置只在本次后台进程里有效，重启恢复 900 秒，不写配置文件，也不改变单次任务超时

warmup 的 JSON 返回这次设置对应的 `idle_timeout_seconds`。status 顶层的同名字段是两组共用的设置，`idle_remaining_seconds` 是后台还有多久退出，执行任务或任何一组不自动释放时为 null；每组自己的 `loaded`、`idle_timeout_seconds`、`idle_remaining_seconds`、`release_pending` 在 `groups.asr`、`groups.tidy` 里

主动 warmup 会预热共享 VAD 与选定模型；重复 warmup 复用模型。直接 transcribe 也可以自动加载，第一次真实推理承担预热。Qwen 默认按需加载；Nano 进程可仅持有共享 VAD，只有选择 Nano 时才加载 Nano 识别权重。用过的模型在后台内保留，到时间、`release` 或 `stop` 才释放

启动竞争最多等 3 秒；启动就绪最多等 8 秒。后台一次只执行一个预热/转写；同模型重复预热合并为控制请求，其他并发推理返回繁忙，除非 HTTP 请求带了 `wait_seconds`。stop 忙时登记当前任务结束后退出，空闲时立即开始退出。每任务 600 秒上限，转码阶段另有 120 秒上限。模型请求写入和响应读取共用任务 deadline；发送使用非阻塞完整写入，请求不得超过 8 MiB。模型超时会终止并回收对应 worker；若有待停止标记则退出，否则恢复接单

### 可撤销的延迟停止

- 正在预热/转写时调用 stop：立即接受并返回，不打断模型；设置 `stop_after_task=true`，任务成功、失败或超时结束后都退出。多次 stop 都表示要停止，不反转标记
- 正在预热时，再次 warmup，要的模型都在正在预热的范围里：撤销待停止标记，不另起任务或重载模型。若带 idle-timeout，更新待生效时长，最后一个显式值优先；省略参数保留待生效值。预热成功后统一生效并从完成时重新计时
- 合并的 warmup 退出 0 只代表控制请求已接受，JSON 为 `accepted=true, ready=false, state="warming"`，沿用正在执行的 `task_id`。第一次等待预热的调用仍会等待实际完成；完成时若将退出，返回 `ready=false, state="stopping"`，不会显示“已就绪”
- 要多加载别的模型的 warmup（比如正在只预热识别时又要整理）、转写期间的 warmup，以及并发 transcribe 仍返回繁忙，不撤销停止标记。进入 stopping 后无法撤销，须等后台退出再启动
- stop --json 返回 `accepted`、`stopped`、`deferred`、`state`、`message`，忙时还有 `task_id` 与 `stop_after_task=true`。`stopped=false` 表示接受请求但进程尚未退出；空闲停止最多等 3 秒，只在 Socket 消失后报告已停止

设置变更与任务完成在同一状态锁下处理，以后台实际接受顺序为准。不是取消推理，也不增加后台守护。预热最终失败时不会应用待生效时长；撤销过的停止意图仍保持撤销

退出码：0 成功；1 依赖/模型/输入或运行错误；2 命令用法错误；3 繁忙；4 任务超时；130 用户中断等待。Ctrl+C 断开 CLI 等待，后台已接收任务仍会完成或超时

## 状态、基础信息与调试日志

这些查询都不会启动后台或预热，也不会延长后台空闲计时

`stt status`（也接受 --json）始终输出 JSON，包括未运行情况。顶层 `schema_version=1`、`ok`、`running`、`state`、`message`；运行时还包含 PID、后台 build、version、install、protocol、included_models、client_build、build_matches、client_install、same_install、usable、unusable_reason、运行时长、空闲倒计时、busy、models、task、last_task 和 log_path

| state | 含义 |
|---|---|
| not_running | 没有运行中的后台，正常查询，退出 0 |
| warming | 正在执行显式 warmup |
| transcribing | 正在转写，首次也可能包含加载 |
| idle | 后台空闲，models 列出仍存活且已完成至少一次推理的模型 |
| stopping | 已进入退出流程，不能再撤销 |
| unreachable | 通信失败，无法确认是否运行，running=null，退出 1 |

状态新增 `stop_after_task`：true 表示当前任务结束后将退出，任务仍运行时 state 保持 warming/transcribing；`pending_idle_timeout_seconds` 是预热成功后待应用的保留时长，null 表示没有待修改值。`idle_timeout_seconds` 始终是当前已生效值；后台未运行时 stop_after_task=false、pending_idle_timeout_seconds=null

`task` 包含 id、action、model、stage、started_at、elapsed_seconds；阶段包括 preparing、decoding、vad、model_warmup、model_inference。vad 和模型阶段可能包含首次加载，当前不把内部加载与计算分别报告成实时阶段，也不估算百分比或剩余任务时间

`last_task` 保留本次后台生命周期内最近一个实际执行任务的 id、阶段、起止时间、耗时、ok、exit_code、message；被繁忙拒绝的请求不会覆盖它。任务结束后 task=null。warmup/transcribe 的 --json 结果新增 task_id，可与状态、日志关联。状态快照可能在任务阶段切换时短暂滞后

`stt info` 输出版本、构建标识、包装形式（`pyinstaller` 独立版 / `zipapp` 开发版）、默认模型、这个构建带的模型及 Python、FFmpeg、Socket、缓存、日志路径和模型缓存目录（`paths.model_caches`）；不进行依赖检查，检查请用 check

`stt logs` 默认文本，`--tail N` 限制 1～1000 行，`--json` 返回 schema_version、ok、exists、path、message、lines、truncated，`--path` 只输出日志路径。读取最多末尾 256 KiB，不自动持续跟随；日志不存在是正常状态（exists=false），读取失败退出 1。升级前保留的旧行可能混有第三方输出

0.1.5 起，后台通过有界队列交给单个写线程追加 JSON 行。单文件 5 MiB，保留上一份 `daemon.log.1`。正常退出排空队列，积压满 2048 条时丢弃新事件。后台模式不持久化第三方标准输出和错误流，前台模式可在终端排查。每个执行任务只写一条 `task_succeeded` 或 `task_failed`，包含任务号、阶段、耗时、退出码及可选的采样明细。排队拒绝写 `task_rejected`。保留启动、停止、释放和预热更新事件。业务事件不记录录音路径、正文、热词或原始异常信息

## 托管目录

固定根目录 `~/Library/Caches/stt/`：

- `run/`：Socket、进程锁、后台日志与内部转码临时文件
- `tmp/`：应用可随时清空的托管空间，`stt temp-dir` 返回这个绝对路径

没有 `--work-dir`，没有 `temp-new`。应用自行命名和写音频，CLI 不处理重名，也不登记文件的录音/使用生命周期。`stt clean` 无条件清空 `tmp/` 内容，可能影响同时正在使用这些文件的请求，由应用协调；清理不跟随符号链接删除外部目标，不碰 run、模型缓存或外部传入文件

普通转写不持久保存录音或结果。内部转码文件放 run 下独立临时目录，正常完成或异常返回时删除；强制杀死后台可能留下内部临时文件。后台日志 `run/daemon.log` 按大小轮转，不包含正常识别的文字输出

## 本机验证（2026-10-30）

- 12 项单元/回归测试通过，包含锁释放、并发拒绝、异常后恢复、超时实际杀死 worker、离线缺模型无下载回退
- Qwen/Nano/sherpa 均通过真实 WAV 转写与主动预热，MP3、热词、简体、JSON 输出通过
- 验证两种帮助形式、子命令帮助、缺文件/模型报错、失效 Socket 恢复、普通 CLI 退出后后台仍存活，以及清理不越过托管目录
- Qwen 主动预热首次完整命令约 12.29 秒，包含 VAD 首次加载约 7.41 秒、Qwen 加载约 3.52 秒与推理约 1.07 秒
- 停止并重新启动后，同一段 4.229 秒音频被动首次转写约 10.66 秒，常驻第二次约 0.33 秒，随后重复主动预热约 0.04 秒
- Nano 主动预热约 18.59 秒，后续同段转写约 1.21 秒；sherpa 约 1.08 秒 / 0.16 秒。这两者是在共享 VAD 已加载的同一后台中顺序测量，不能当完整独立冷启动排名

均为本次单次观察，不是清空系统页缓存后的统计分布。此前模型加载＋预热数字不包含完整命令、VAD 和音频流水线开销

本地验收证据：`.temp/logs/stt-cli-tests.log`、`stt-cli-smoke.json`、`stt-cli-contract.json`、`stt-cli-warmup.json`、`stt-cli-latency.json`

2026-10-30 增加 check：16 项单元/回归测试通过，本机全部 25 项检查通过；逐模型检查、空 HOME 缺模型退出 1 且不创建缓存目录已验证。证据 `.temp/logs/stt-check-tests.log`、`stt-check-all.json`、`stt-check-contract.json`。该轮未重新跑模型推理

2026-10-30 状态/日志增强：累计 19 项单元/回归测试通过；真实预热状态、繁忙拒绝、成功/失败记录、日志任务关联和停止后的 JSON 状态通过。证据 `.temp/logs/stt-diagnostics-tests.log`、`stt-diagnostics-live.json`

2026-10-30 审查修复：发送管道超时/部分写入与构建配置标识问题已修复，新增 5 项回归，累计 24 项测试通过。测试日志 `.temp/logs/stt-review-fixes-tests.log`；已重新构建并维护 ~/.local/bin/stt 软链接

2026-10-31 保活设置：新增 warmup --idle-timeout，支持正整数秒数与 -1，重复预热更新设置并续期。新增 8 项回归，累计 32 项测试通过；真实 Qwen 后台验证同 PID 修改、已热模型复用、省略值沿用和 2 秒空闲退出通过。已重新构建并维护软链接，验收后台已退出。证据 `.temp/logs/stt-idle-timeout-tests.log` / `stt-idle-timeout-live.json`

2026-10-31 延迟停止：stop 忙时登记任务结束后退出，同模型重复 warmup 可以撤销并更新待生效时长；status 暴露停止意图与待生效值，stop 支持 JSON。新增 8 项回归，累计 40 项通过；真实 Qwen 验证“stop → warmup 撤销并保留同 PID”和“stop → 预热完成 → 后台退出”通过。已重新构建和维护软链接，验收后台已停止。证据 `.temp/logs/stt-deferred-stop-tests.log` / `stt-deferred-stop-live.json`

2026-11-02 提示词入口：已加入 Qwen --system-prompt 与 TalkMore v1 --context-stdin 能力声明，保留热词独立参数，返回实际使用标记。新增 9 项回归，累计 49 项通过；真实 Qwen 验证系统提示、上下文、组合、非法输入回退、静音和后续普通转写通过，合成校验标记未出现在后台日志中。已重新构建及维护软链接，并恢复原 Qwen 后台 -1 常驻设置。证据 `.temp/logs/stt-prompts-tests.log` / `stt-prompts-live.json`；尚未验收 TalkMore GUI 自动截图链路或识别质量提升

2026-11-02 不支持模型的参数行为统一：Nano/sherpa 收到 --system-prompt 或 --context-stdin 均报错退出 2，不再对不支持的模型静默回退。新增 CLI 启动前拒绝回归，后台协议也验证模型支持范围，累计 50 项测试通过。Qwen 的无效上下文数据回退行为不变；Help 与构建已同步

2026-11-05 热词改成解码时加分：`--hotword` 不再拼进提示词，新增 `--hotword-file`，最多 5,000 个，失控的段自动去掉加分重跑，`--json` 返回写出的热词；合成语音复测 240 / 3,000 个词与实验一致。规则分 english、replace、numbers、format 四组整组开关，去掉快捷短语，format 里加了感叹号改逗号

2026-11-05 边录边转：`transcribe` 新增 `--from` / `--final`，返回 `done_until`，按文件实际大小读还在写的 WAV；一口气超过 25 秒不停时改在 15–25 秒之间最安静处切开（原来是 VAD 在 29 秒处硬切，会从词中间切开）。合成的 4 段 1–2 分钟长口述，录完后的等待从 3–7 秒降到 0.6–1 秒

2026-11-09 本机 HTTP：新增 `stt serve`，后台默认开 `127.0.0.1:29556`，`/v1/transcribe`、`/v1/tidy`、`/v1/warmup`、`/v1/status`，音频传绝对路径或 URL；规则层改在后台执行
