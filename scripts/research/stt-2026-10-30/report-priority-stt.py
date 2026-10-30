"""2026-10-30 实验复现配方；从项目根运行，前置条件见同目录 README"""
import json,sys,hashlib,statistics
from pathlib import Path
sys.path.insert(0,'scripts')
from fair_stt_report import score,normalize
r=Path('data/outputs/priority-stt-2026-10-30');manifest=Path('data/input/fair-2026-10-30/manifest.json');m=json.loads(manifest.read_text())['samples'];cases={x['case_id']:x for x in m};summary=json.loads((r/'summary.json').read_text());q=json.loads((r/'qwen.json').read_text());old=json.loads(Path('data/outputs/fair-2026-10-30/summary.json').read_text())
def metrics(rows):
 groups={}
 for x in rows:
  c=cases[x['case_id']]
  if c['group']=='silence' or '[UNK]' in c['reference']:continue
  e,n=score(c['reference'],x['text'],c['group']);g=groups.setdefault(c['group'],[0,0]);g[0]+=e;g[1]+=n
 return groups
def fmt(g):return ['%.2f%%'%(100*g[k][0]/g[k][1]) for k in ['zh','mixed','en']]
lines=['# 高优先级 STT 验证结果','', '2026-10-30，M4 Max / 64 GiB。本轮完成 Qwen 全量、Apple 原生探针、FSMN-VAD 与长音频分段实验','', '## Qwen 100 条与历史基线','', '- 冻结集 100 条真人语音 / 569.686 秒，另加 3 条纯静音；固定 20 条再测三轮，共 163 次。质量仍排除含 [UNK] 的 4 条，使用原规范化评分脚本','- Qwen 固定原 0.6B 8bit revision、MLX、temperature=0、max_tokens=256、无热词/无 VAD/自动语言。输入预加载，加载和预热不计入识别耗时','- 本轮与历史基线不是同一时刻重跑；没有持续采样外部 GPU 负载，CPU 与 MLX 路线不同，速度是实际配置观察，不作纯模型或纯后端归因','', '| 配置 | 100 条秒数 | RSS 峰值 GiB | 中文 CER | 混读 MER | 英文 WER |','|---|---:|---:|---:|---:|---:|']
for key in ['fun-asr-nano--fun-asr-nano-2512--cpu','sherpa-onnx--sensevoice-int8-2024-07-17--cpu']:
 d=next(x for x in old if x['config']==key);rows=[json.loads(x) for x in (Path('data/outputs/fair-2026-10-30')/key/'rows.jsonl').read_text().splitlines()];g=metrics([x for x in rows if x['repeat']==0]);lines.append('| %s | %.2f | %.2f | %s | %s | %s |'%(key,d['inference_seconds'],d['peak_rss_mib']/1024,*fmt(g)))
g=metrics([x for x in q['rows'] if x['repeat']==0]);s=summary['qwen'];lines.append('| Qwen 0.6B 8bit / MLX | %.2f | %.2f | %s | %s | %s |'%(s['speech_seconds'],s['peak_rss_mib']/1024,*fmt(g)))
lines+=['','Qwen 加载 %.2f 秒、预热 %.2f 秒，MLX 分配峰值 %.2f GiB，不能和 RSS 相加。20 条测速三轮为 %s 秒；波动明显，不能将单次快值作保证。纯静音本轮 3/3 返回空文本'%(q['load_seconds'],q['warm_seconds'],q['mlx_peak_bytes']/1024**3,', '.join('%.2f'%x for x in s['repeat_seconds'])),'','## Apple 原生','', '固定 zh_CN，使用已有系统资产；4 条中文/混读，另 3 条静音与 135 秒中文压力样本。没有安装英文资产，未测纯英文。不提供包装进程 RSS 排名，因为识别由系统服务执行；耗时含文件读取与分析器初始化，与 Python 纯推理口径不同','', '| 样本 | 秒数 | 结果 |','|---|---:|---|']
apple=json.loads((r/'apple.json').read_text())+json.loads((r/'apple-extra.json').read_text())
for x in apple:
 d=x['result'];text=d['text'] if x['case_id']!='zh-controlled' else '完整输出见 apple-extra.json';lines.append('| %s | %.3f | %s |'%(x['case_id'],d['seconds'],text or '空文本'))
ref=Path('data/input/priority-stt-2026-10-30/zh-controlled.txt').read_text();e,n=score(ref,apple[-1]['result']['text'],'zh');lines+=['','中文压力样本错误 %d/%d（%.2f%%），纯静音有 2/3 输出“我”。仅小样本，不能认定已替代现有主线'%(e,n,100*e/n),'','## VAD 与完整转写','', '复用本地 FSMN-VAD，CPU 4 线程；检测区间前后各留 200ms、合并重叠，空区间直接返回空文本。VAD 100 语音 + 3 静音共 %.3f 秒，无整条语音漏检，3 条静音均无语音区间。无整条漏检不代表没有局部切字，以下补测切段后文字指标'%summary['vad']['seconds'],'', '| VAD 后配置 | 100 条秒数（含 VAD） | 中文 CER | 混读 MER | 英文 WER |','|---|---:|---:|---:|---:|']
vad_scores={}
for name in ['sherpa','nano','qwen']:
 d=json.loads((r/f'vad-asr-{name}.json').read_text());assert len(d['rows'])==103
 g=metrics(d['rows']);seconds=sum(x['seconds']+x['vad_seconds'] for x in d['rows'] if cases[x['case_id']]['group']!='silence');vad_scores[name]=dict(groups=g,seconds=seconds)
 lines.append('| %s | %.2f | %s | %s | %s |'%(name,seconds,*fmt(g)))
lines+=['','VAD 通过本轮纯静音门槛；不同模型切段前后的准确率有得有失，不自动修改日常 CLI 默认设置。VAD 加载单列于 vad.json，流水线汇总时间不含模型加载','', '## 长音频','', '- 中文 135.435 秒：20 条 AISHELL + 人工插入静音，有原始参考与时间轴；这是受控拼接压力测试，不冒充连续自然讲话','- 英文 124.993 秒：已有 LibriVox 连续录音，保留原 MP3 与规范化 WAV；没有逐字标准答案，不计算准确率，不能据此声称自然长会议验收完成','- 对比固定 30 秒无重叠切段与 VAD 留边切段；同一模型顺序执行。长样本仅一轮，所有模型参数保持不变','', '| 模型 | 音频 | 固定切段秒数 | VAD 秒数（含检测） | 中文错误数：固定→VAD |','|---|---|---:|---:|---|']
for name in ['sherpa','nano','qwen']:
 d=summary['long-'+name]
 for cid in ['zh-controlled','alice-natural']:
  a=next(x for x in d if x['case_id']==cid and x['mode']=='fixed30');b=next(x for x in d if x['case_id']==cid and x['mode']=='vad');err='%d→%d / 281'%(a['errors'][0],b['errors'][0]) if a['errors'] else '无标准答案'
  lines.append('| %s | %s | %.2f | %.2f | %s |'%(name,cid,a['seconds'],b['seconds'],err))
lines+=['','## 结论','', '- Nano 保留中文质量优先路线；Qwen 成为值得保留的速度/质量折中候选，混读本轮错误率优于 Nano，但中文和英文未超过 Nano','- sherpa 继续作为最低延迟候选；Apple 可用且小样本运行轻快，但混读与静音仍有问题，暂不扩大模型清单','- VAD 应进入后续工程集成：静音保护有效，中文压力样本切段质量改善；有额外调用开销，不能宣传所有场景加速','- 自然长中文、噪声/远场、多说话人和人工字幕边界仍未验收。这轮完成的是两分钟级流水线验证，不等于小时级会议能力','', '## 证据与复现','', '- 输出、逐条时间、原始文本、分段、进程状态：`data/outputs/priority-stt-2026-10-30/`','- 原音/参考/时间轴/哈希：原冻结集与 `data/input/priority-stt-2026-10-30/`','- Qwen 固定 revision 与依赖沿用 `data/outputs/mlx-probe-2026-10-30/models.json`、`requirements.txt`','- 脚本位于 `scripts/research/stt-2026-10-30/`：qwen-full.py、vad-probe.py、long-probe.py、vad-asr-probe.py、run-long-probe.py、run-vad-asr-probe.py、report-priority-stt.py；Apple Swift 源码在 `scripts/research/stt-2026-10-30/apple-probe.swift`','- Apple API 核对：[官方文件输入接口](https://developer.apple.com/documentation/speech/speechanalyzer/start(inputaudiofile:finishafterfile:))','- 原始 LibriVox 来源：https://archive.org/download/aliceinwonderland_drama_1310_librivox/aliceinwonderland_00_gerstenberg_128kb.mp3']
(r/'report.generated.md').write_text('\n'.join(lines)+'\n');(r/'vad-scores.json').write_text(json.dumps(vad_scores,indent=2));print(json.dumps(vad_scores,indent=2))
