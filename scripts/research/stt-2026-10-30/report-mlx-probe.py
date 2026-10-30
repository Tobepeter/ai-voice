"""2026-10-30 实验复现配方；从项目根运行，前置条件见同目录 README"""
import json,sys
from pathlib import Path
sys.path.insert(0,'scripts')
from fair_stt_report import score
r=Path('data/outputs/mlx-probe-2026-10-30');cases=json.loads((r/'cases.json').read_text());ids={c['case_id'] for c in cases}; comparisons={}
for name in ['fun-asr-nano--fun-asr-nano-2512--cpu','sherpa-onnx--sensevoice-int8-2024-07-17--cpu','whisper-cpp--large-v3-turbo-q5_0--metal']:
 rows=[json.loads(l) for l in (Path('data/outputs/fair-2026-10-30')/name/'rows.jsonl').read_text().splitlines()]
 comparisons[name]=[x for x in rows if x['case_id'] in ids and x['repeat']==0]
for kind in ['qwen','whisper']:comparisons[kind]=json.loads((r/f'{kind}.json').read_text())['rows']
summary=[]
for name,rows in comparisons.items():
 by={x['case_id']:x for x in rows};groups={}
 for c in cases:
  e,n=score(c['reference'],by[c['case_id']]['text'],c['group']);g=groups.setdefault(c['group'],[0,0]);g[0]+=e;g[1]+=n
 summary.append(dict(engine=name,seconds=sum(x['seconds'] for x in rows),errors=groups))
(r/'comparison.json').write_text(json.dumps(dict(summary=summary,rows=comparisons),ensure_ascii=False,indent=2))
lines=['# MLX 轻量候选验证','', '2026-10-30，M4 Max / 64 GiB。两模型各完成 5 条、均正常退出。这是可用性小样本，不替代 100 条正式排名','', '## 方法与边界','', '- 固定冻结集内 2 中文、2 混读、1 英文，共 %.3f 秒；PCM16/16k 单声道预载 float32，无 VAD、无热词、自动语言，顺序运行'%sum(c['duration'] for c in cases),'- Qwen 0.6B 8bit，temperature=0、max_tokens=256；MLX Whisper turbo FP16，temperature=0、不沿用上一段文本。MLX 默认贪心与旧 whisper.cpp beam5 不同，不能归因成纯后端差距','- 新模型只测一轮，旧模型提取正式轮同样本记录，并非同一时刻重跑；未持续监控其他应用 GPU 负载。耗时仅为本轮观察，不能作为严格速度排名','- 加载包含模块导入，首次编译/系统缓存可能影响结果；不将首次加载直接解释为模型常态启动成本','- RSS 与 MLX 分配峰值是不同口径，不相加；RSS 不代表完整统一内存占用','', '## 本轮结果','', '| 模型 | 5 条识别秒数 | 加载秒数 | 预热秒数 | RSS 峰值 GiB | MLX 分配峰值 GiB |','|---|---:|---:|---:|---:|---:|']
for kind in ['qwen','whisper']:
 d=json.loads((r/f'{kind}.json').read_text());lines.append(f"| {kind} | {sum(x['seconds'] for x in d['rows']):.3f} | {d['load_seconds']:.2f} | {d['warm_seconds']:.2f} | {d['peak_rss_mib']/1024:.2f} | {d['mlx_peak_bytes']/1024**3:.2f} |")
lines+=['','## 同样本历史对照','', '| 模型 | 5 条秒数 | 中文错误/字 | 混读错误/单元 | 英文错误/词 |','|---|---:|---:|---:|---:|']
for s in summary:lines.append('| %s | %.3f | %s | %s | %s |'%(s['engine'],s['seconds'],*['%s/%s'%tuple(s['errors'][g]) for g in ['zh','mixed','en']]))
lines+=['','## 原始答案与逐条输出','']
for c in cases:
 lines += ['### '+c['case_id'],'','原音：`'+c['audio']+'`','','参考：'+c['reference'],'']
 for name,rows in comparisons.items():lines.append('- '+name+'：'+next(x['text'] for x in rows if x['case_id']==c['case_id']))
 lines.append('')
lines+=['## 决策与产物','', '- Qwen 通过轻量门槛，值得后续进入冻结 100 条正式对照，但 5 条不足以替换 Nano 质量主线','- mlx-whisper 可运行且本轮识别快于音频时长，但混读省略明显、首次加载偏长；暂不优先扩大，保留已有 whisper.cpp turbo Q5 基线','- Apple SpeechTranscriber 可用，已安装 zh_CN/zh_TW；仅完成可用性查询，未完成转写，不列入质量比较','- 模型走固定全局 Hugging Face 缓存，主权重 SHA256 已核对；隔离环境未改变主工程依赖','- 原始输出、版本、固定 revision、文件哈希及进程退出记录：`data/outputs/mlx-probe-2026-10-30/`','- 脚本：`scripts/research/stt-2026-10-30/mlx-probe.py`、`run-mlx-probe.py`、`report-mlx-probe.py`；环境：`.temp/playground/mlx-stt/.venv`','- 两份模型下载分别 220.85 秒与 %.2f 秒；此前网络低速为历史准备问题，不作为推理性能证据'%json.loads((r/'models.json').read_text())[1]['download_seconds']]
(r/'report.generated.md').write_text('\n'.join(lines)+'\n')
print(json.dumps(summary,ensure_ascii=False,indent=2))
