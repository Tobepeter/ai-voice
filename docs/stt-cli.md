# stt 本机命令

当前面向 macOS 本机使用，默认 Qwen3-ASR 0.6B 8bit / MLX，可选 Nano / sherpa。缺少依赖、环境或模型直接报错，不安装、不下载；CLI 模型进程禁止网络连接

## 构建与链接

在项目根目录执行一条命令：

```bash
python3 scripts/build-stt.py
# 或 pnpm build:stt
```

构建产物 `dist/stt` 已加入 Git 忽略；构建自动建立 `~/.local/bin/stt -> 本工程/dist/stt` 软链接。不会覆盖其他同名程序。将 `~/.local/bin` 放入 PATH 后即可任意目录调用；也可用完整路径 `~/.local/bin/stt`

产物是 Python zipapp，包含项目代码和预热录音，约 122 KiB；不是附带 Python / 推理库的独立二进制。构建固定当前工程两个 Python 环境和 FFmpeg 路径，移动工程或环境后需要重新构建。运行不读取源码目录；依赖与权重仍外置。构建标识覆盖代码、预热资源、运行配置与构建脚本；仅运行路径变化也会识别为不同构建。重新构建后运行 `stt stop` 结束旧版本后台，下一次调用自动启动新版本

打包说明：zipapp 是 Python 可执行 ZIP 代码归档，运行时仍需要包外解释器。当前构建没有调用 PyInstaller。PyInstaller 会使用自己的启动与归档机制收集解释器和依赖，并非在 zipapp 上附加运行时；此前讨论的完整发行包尚未实现，116 KiB 不能当成完整运行环境的大小

从新 checkout 准备的命令、模型版本与缺口见 [复现说明](reproducibility.md)

构建前自行准备：

- Python 3.11+ 与主环境 `.venv`：`funasr`、`torch`、`sherpa_onnx`、`soundfile`、`opencc`，原工程依赖见 `pyproject.toml` / `uv.lock`
- MLX 环境 `.temp/playground/mlx-stt/.venv`：`mlx`、`mlx_audio`、`soundfile`、`opencc`，现有直接依赖见 `configs/stt-ui-requirements.txt`
- PATH 中可用的 FFmpeg
- 预热物料 `data/input/zh-clean-001.wav`：已有 AISHELL 4.229 秒样本，来源见 `data/reports/materials-manifest.md`；构建时复制进命令包，运行不依赖原文件
- 模型：Qwen 0.6B 8bit 固定 HF revision、Nano 固定 SHA256 的 ModelScope 缓存、sherpa SenseVoice INT8 固定 HF revision，以及共享的 FSMN-VAD 模型。缓存约定与既有实验相同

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
stt transcribe ./audio.wav --raw
stt transcribe ./audio.wav --json
stt transcribe ./audio.wav > result.txt

stt warmup
stt warmup --model nano --json
stt check                      # 默认 JSON，检查全部三个模型
stt check --model qwen          # 只检查 Qwen 所需条件
stt status                     # 始终输出 JSON，不自动启动
stt info                       # 版本、构建和路径信息
stt logs --tail 100             # 日志末尾 100 行
stt logs --json                # 第三方程序读取日志
stt logs --path                # 只获取日志文件路径
stt stop
stt temp-dir
stt clean
```

普通转写 stdout 只有文本，默认 OpenCC t2s 简体；错误写 stderr。`--raw` 保留原始字形；`--json` 包含原文、分段、加载、识别、转码、VAD、简体转换和总耗时。`--hotword` 可重复，Qwen/Nano 支持，sherpa 明确报不支持

输入路径相对于调用命令时的目录解析，再作为绝对路径传给后台。FFmpeg 解码为 16k 单声道，VAD 自动分段；音频由外部应用提供，CLI 不录音，不实现麦克风实时转写。返回的分段边界来自 VAD，不是精确逐字字幕

## 环境检查接口

`stt check` 默认输出 JSON，也接受 `--json`；`--model all|qwen|nano|sherpa` 限定范围，默认 all。退出码 0 表示所选范围的静态检查通过，1 表示有检查失败，2 表示命令用法错误

顶层字段：`schema_version: 1`、`scope`、`level: "static"`、`ok`、`message`、`checks`。每条检查包含：

| 字段 | 含义 |
|---|---|
| `id` | 稳定的检查标识，如 python.main、python.mlx.mlx_audio、model.qwen、cache.tmp |
| `status` | ok / error |
| `code` | 可供程序判断的状态码 |
| `message` | 给人阅读的说明，不建议程序解析此文案 |
| `required_for` | 依赖此条件的模型名列表 |
| `path` | 相关解释器、工具、模型或目录路径（适用时） |
| `details` | 模块检测信息或 required_files / missing_files 等细节（适用时） |

状态码：OK、PYTHON_UNAVAILABLE、PYTHON_VERSION、DEPENDENCY_MISSING、DEPENDENCY_UNCHECKED、FFMPEG_UNAVAILABLE、MODEL_FILES_MISSING、CACHE_UNAVAILABLE、PLATFORM_UNSUPPORTED、ARCH_UNSUPPORTED、BUILD_CONFIG_MISSING

检查不会启动后台、加载模型、下载/安装、创建缓存目录或试写文件；只在固定解释器内运行轻量模块发现探针，并执行 FFmpeg -version，各子进程最多 5 秒。模型检查采用约定的全局缓存路径，报告必要文件缺失、空文件或不可读；不校验权重哈希。目录权限只是只读权限预判

这是静态检查：模块可发现不保证所有原生库都能导入，文件存在不保证模型内容正确，目录权限预测不保证实际写入一定成功。需要真实加载与推理验收时再显式运行 warmup/transcribe

边界：当前 zipapp 自己也依赖主 Python 解释器；若连启动 CLI 的解释器都已删除，shell 启动器只能打印原有错误并退出，无法运行 Python 生成此 JSON。检查可以结构化报告缺少 MLX 环境、其他依赖及模型，但不是脱离 Python 的诊断程序

## 后台与并发

首次 transcribe/warmup 自动启动独立后台，用 Unix Socket 通信。终端命令退出后后台持有模型，空闲 15 分钟退出；status 不延长空闲时间。没有开机自启、崩溃守护或外部保活工具，退出后下一次调用重新启动

主动 warmup 会预热共享 VAD 与选定模型；重复 warmup 复用模型。直接 transcribe 也可以自动加载，第一次真实推理承担预热。Qwen 默认按需加载；Nano 进程可仅持有共享 VAD，只有选择 Nano 时才加载 Nano 识别权重。显式用过的模型在后台内保留，stop/闲置退出统一释放

启动竞争最多等 3 秒；启动就绪最多等 8 秒。后台一次只执行一个预热/转写，其他任务立即返回繁忙，不无限排队；忙时 stop 同样返回繁忙。每任务 600 秒上限，转码阶段另有 120 秒上限。模型请求写入和响应读取共用任务 deadline；发送使用非阻塞完整写入，请求不得超过 8 MiB。模型超时会终止并回收对应 worker 后恢复接单

退出码：0 成功；1 依赖/模型/输入或运行错误；2 命令用法错误；3 繁忙；4 任务超时；130 用户中断等待。Ctrl+C 断开 CLI 等待，后台已接收任务仍会完成或超时

## 状态、基础信息与调试日志

这些查询都不会启动后台或预热，也不会延长后台空闲计时

`stt status`（也接受 --json）始终输出 JSON，包括未运行情况。顶层 `schema_version=1`、`ok`、`running`、`state`、`message`；运行时还包含 PID、后台 build、client_build、build_matches、运行时长、空闲倒计时、busy、models、task、last_task 和 log_path

| state | 含义 |
|---|---|
| not_running | 没有运行中的后台，正常查询，退出 0 |
| warming | 正在执行显式 warmup |
| transcribing | 正在转写，首次也可能包含加载 |
| idle | 后台空闲，models 列出仍存活且已完成至少一次推理的模型 |
| stopping | 已请求退出 |
| unreachable | 通信失败，无法确认是否运行，running=null，退出 1 |

`task` 包含 id、action、model、stage、started_at、elapsed_seconds；阶段包括 preparing、decoding、vad、model_warmup、model_inference。vad 和模型阶段可能包含首次加载，当前不把内部加载与计算分别报告成实时阶段，也不估算百分比或剩余任务时间

`last_task` 保留本次后台生命周期内最近一个实际执行任务的 id、阶段、起止时间、耗时、ok、exit_code、message；被繁忙拒绝的请求不会覆盖它。任务结束后 task=null。warmup/transcribe 的 --json 结果新增 task_id，可与状态、日志关联。状态快照可能在任务阶段切换时短暂滞后

`stt info` 输出版本、构建标识、zipapp 包装形式、默认/支持模型及 Python、FFmpeg、Socket、缓存、日志路径；不进行依赖检查，检查请用 check

`stt logs` 默认文本，`--tail N` 限制 1～1000 行，`--json` 返回 schema_version、ok、exists、path、message、lines、truncated，`--path` 只输出日志路径。读取最多末尾 256 KiB，不自动持续跟随；日志不存在是正常状态（exists=false），读取失败退出 1。日志文本混有第三方库输出和本程序 JSON 事件，不能把每行都当 JSON 解析

后台增加 daemon_started、daemon_stopped、stop_requested、task_started、task_stage、task_succeeded、task_failed 事件，带 UTC 时间和适用的 task_id。正常转写文本和热词不写入事件日志，错误信息可能含本地路径。日志仍是每次后台启动覆盖，不是永久任务历史；读取有大小上限不代表文件有自动轮转

## 托管目录

固定根目录 `~/Library/Caches/stt/`：

- `run/`：Socket、进程锁、后台日志与内部转码临时文件
- `tmp/`：应用可随时清空的托管空间，`stt temp-dir` 返回这个绝对路径

没有 `--work-dir`，没有 `temp-new`。应用自行命名和写音频，CLI 不处理重名，也不登记文件的录音/使用生命周期。`stt clean` 无条件清空 `tmp/` 内容，可能影响同时正在使用这些文件的请求，由应用协调；清理不跟随符号链接删除外部目标，不碰 run、模型缓存或外部传入文件

普通转写不持久保存录音或结果。内部转码文件放 run 下独立临时目录，正常完成或异常返回时删除；强制杀死后台可能留下内部临时文件。后台日志 `run/daemon.log` 每次启动覆盖，不包含正常识别的文字输出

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
