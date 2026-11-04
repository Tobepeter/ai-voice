# 转写后处理评测配方

研究目标、测试物料和期望行为见 [docs/postprocess-research.md](../../../docs/postprocess-research.md)，结果见 [评测报告](../../../data/reports/postprocess-llm.md)

## 文件

| 文件 | 作用 |
|---|---|
| `materials.py` | 读取 `configs/postprocess/` 下的物料、示范、提示词和候选模型 |
| `scoring.py` | 规则初筛：短句和长文共用 |
| `download.py` | 从魔搭同名仓库下载候选模型到 `~/.cache/modelscope/hub/models`；基础模型只有 bf16 原版，下载后本机量化到 `~/.cache/ai-voice/mlx/` |
| `verify.py` | 逐个文件核对下载结果与 HF 固定 revision 是否一致 |
| `bench.py` | 单个模型跑全部用例，记录速度、内存和输出；`--cases verbose / request` 跑啰嗦口语、输入像请求专项 |
| `prefix_cache.py` | 在示范对话提示下，对比完整预填充与复用固定前缀 KV 缓存 |
| `chunking.py` | 切块与分段规则，聊天版和基础模型共用 |
| `pipeline.py` | 在选配置的整理流程：切块、列举提示、追问、分段、繁转简、兜底；`longform.py` 和调试台共用 |
| `rules.py` | 规则层，配置见 `configs/postprocess/rules.yaml`：分 4 组整组开关：英文写法（拼读合并、单字母连写、词表）、替换表、数字、格式（句首叹词、句尾啊改呀、标点规范、感叹号改逗号、中英文空格、去段尾句号） |
| `rules_eval.py` | 跑 `configs/postprocess/rules-cases.yaml` 的规则用例，生成左右对照页 `data/outputs/postprocess/rules.html` |
| `pipeline_eval.py` | 短句走完整流程的评测，生成 `pipeline.json` |
| `longform.py` | 长文：整段处理作对照；切块逐块处理，规则提示是否成列表、不符时追问一轮，再按规则分段 |
| `completion.py` | 基础模型：不用聊天模板，用「原文：… / 整理：…」续写格式跑短句和长文 |
| `guard.py` | 兜底规则：输出和原文重合度太低时退回原文，统计在选模型的触发情况 |
| `screen_fix.py` | 屏幕纠错：借屏幕文字把听错的词改回来，读音校验把关；和整理共用 4B，纠错时关掉 LoRA；stt 和 `screen_eval.py` 共用 |
| `screen_eval.py` | 跑 `configs/postprocess/screen-cases.yaml`，按类别统计，生成 `screen.json` |
| `lora_data.py` | 生成 LoRA 训练候选：下载并核对 CS2W、TextRewrite，按规则筛选，加上按 `configs/postprocess/lora.yaml` 模板生成的自制样本，去掉和测试物料相近的 |
| `lora_screen.py` | 用现在的整理流程把候选过一遍，分成已会、接近、不会，标出答案可疑和答非所问，生成 `lora-screen.json` |
| `lora_build.py` | 按预筛结果组训练集和验证集（mlx-lm 对话格式，短提示词） |
| `lora_train.py` | 限速版训练入口：不锁内存并给 MLX 设上限、降低优先级、每步之间停一会儿，其余参数交给 `mlx_lm lora` |
| `lora_eval.py` | 在 LoRA 验证集上评测某个配置，统计原来不会、现在已会的变化 |
| `report.py` | 规则初筛并汇总，生成 `review.md`、`summary.json`、`prefix-cache.json`、`long.json`、`verbose.json` 和 `request.json` |
| `view_cases.py` | 把物料渲染成 `data/outputs/postprocess/cases.html`，方便阅读 |
| `view_long.py` | 把长文结果渲染成 `data/outputs/postprocess/long.html`，并排对比整段和切块，标出没删掉的改口 |

## 运行

从项目根执行，环境按 [复现说明](../../../docs/reproducibility.md) 准备，并加上 `--extra postprocess`（mlx-lm）

```bash
.venv/bin/python scripts/research/postprocess/download.py
.venv/bin/python scripts/research/postprocess/verify.py
.venv/bin/python scripts/research/postprocess/bench.py qwen3.5-4b-4bit --runs 2
.venv/bin/python scripts/research/postprocess/bench.py qwen3.5-4b-4bit --runs 2 --prompt fewshot
.venv/bin/python scripts/research/postprocess/prefix_cache.py qwen3.5-4b-4bit
.venv/bin/python scripts/research/postprocess/longform.py qwen3.5-9b-4bit
.venv/bin/python scripts/research/postprocess/completion.py qwen3.5-4b-base-4bit
.venv/bin/python scripts/research/postprocess/bench.py qwen3.5-4b-4bit --prompt fewshot --cases verbose
.venv/bin/python scripts/research/postprocess/bench.py qwen3.5-4b-4bit --prompt fewshot --cases request
.venv/bin/python scripts/research/postprocess/completion.py qwen3.5-4b-base-4bit --cases verbose --skip-long
.venv/bin/python scripts/research/postprocess/report.py
.venv/bin/python scripts/research/postprocess/guard.py qwen3.5-4b-4bit
.venv/bin/python scripts/research/postprocess/pipeline_eval.py
.venv/bin/python scripts/research/postprocess/lora_data.py
.venv/bin/python scripts/research/postprocess/lora_screen.py
.venv/bin/python scripts/research/postprocess/lora_build.py
.venv/bin/python scripts/research/postprocess/lora_train.py --config configs/postprocess/lora-train-v2.yaml --model <4B 模型目录>
.venv/bin/python scripts/research/postprocess/lora_eval.py --adapter data/models/postprocess-lora/qwen3.5-4b-v1-step300
.venv/bin/python scripts/research/postprocess/pipeline_eval.py --adapter data/models/postprocess-lora/qwen3.5-4b-v1-step300
.venv/bin/python scripts/research/postprocess/rules_eval.py
.venv/bin/python scripts/research/postprocess/screen_eval.py
.venv/bin/python -m unittest tests.test_postprocess_rules
```

- 下载走魔搭；国内网络下要绕开代理，`verify.py` 再访问 HF API 核对 revision
- 每个模型单独一个进程，避免内存互相影响；第一次调用只做预热，不计入结果
- 贪心解码，`enable_thinking=False`，最多生成 256 个 token
- 完整输出在 `data/outputs/postprocess/`，Git 不包含；汇总在 `data/reports/postprocess-evidence/`

- `pipeline_eval.py`、`longform.py`、`lora_eval.py` 都支持 `--adapter`（加载 LoRA）、`--no-shots`（不放示范）、`--prompt lora`（换成 LoRA 训练时的短提示词），结果文件名带上配置标签
- LoRA 检查点按步数保存在 `data/models/postprocess-lora/qwen3.5-4b-v1/`；评测某一步时，把 `adapter_config.json` 和对应的 `0000300_adapters.safetensors`（改名为 `adapters.safetensors`）放进单独的目录
- 训练用 `lora_train.py`：直接用 `mlx_lm lora` 时会把可锁定内存设到约 52 GB（64 GB 的机器），实测训练期间系统锁定内存最高 38.7 GB，日常使用会卡；限速版最高 28.9 GB（空闲时 9.5 GB），损失和速度不变
