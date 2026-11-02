# 转写后处理评测配方

研究目标、测试物料和期望行为见 [docs/postprocess-research.md](../../../docs/postprocess-research.md)，结果见 [评测报告](../../../data/reports/postprocess-llm.md)

## 文件

| 文件 | 作用 |
|---|---|
| `materials.py` | 读取 `configs/postprocess/` 下的物料、示范、提示词和候选模型 |
| `scoring.py` | 规则初筛：短句和长文共用 |
| `download.py` | 从魔搭同名仓库下载候选模型到 `~/.cache/modelscope/hub/models` |
| `verify.py` | 逐个文件核对下载结果与 HF 固定 revision 是否一致 |
| `bench.py` | 单个模型跑全部用例，记录速度、内存和输出 |
| `prefix_cache.py` | 在示范对话提示下，对比完整预填充与复用固定前缀 KV 缓存 |
| `longform.py` | 长文：整段处理作对照；切块逐块处理，规则提示是否成列表、不符时追问一轮，再按规则分段 |
| `report.py` | 规则初筛并汇总，生成 `review.md`、`summary.json`、`prefix-cache.json` 和 `long.json` |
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
.venv/bin/python scripts/research/postprocess/report.py
```

- 下载走魔搭；国内网络下要绕开代理，`verify.py` 再访问 HF API 核对 revision
- 每个模型单独一个进程，避免内存互相影响；第一次调用只做预热，不计入结果
- 贪心解码，`enable_thinking=False`，最多生成 256 个 token
- 完整输出在 `data/outputs/postprocess/`，Git 不包含；汇总在 `data/reports/postprocess-evidence/`
