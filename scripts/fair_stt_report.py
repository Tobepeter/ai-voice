"""固定文本规范化与按场景汇总，保留每条原始输出"""
from __future__ import annotations

import csv
import json
import re
import statistics
import unicodedata
from collections import defaultdict
from pathlib import Path

import cn2an
import numpy as np
from opencc import OpenCC

from ai_voice.eval.metrics import edit_distance

CONVERTER = OpenCC("t2s")
ROOT = Path("data/outputs/fair-2026-10-30")


def normalize(text, canonical=True):
    text = unicodedata.normalize("NFKC", text).lower().replace("’", "'")
    if canonical:
        text = CONVERTER.convert(text)
        text = cn2an.transform(text, "an2cn")
        text = cn2an.transform(text, "cn2an")
    # Apostrophes remain inside English words; Chinese character spacing is ignored by tokenization
    text = re.sub(r"(?<=[a-z])'(?=[a-z])", "", text)
    return " ".join("".join(c if (c.isalnum() or c.isspace()) else " " for c in text).split())


def tokens(text, group, canonical=True):
    text = normalize(text, canonical)
    if group == "zh":
        return list(text.replace(" ", ""))
    if group == "en":
        return text.split()
    return re.findall(r"[\u3400-\u9fff]|[a-z]+|[0-9]+|[^\W\s]", text)


def score(reference, text, group, canonical=True):
    a, b = tokens(reference, group, canonical), tokens(text, group, canonical)
    return edit_distance(a, b), len(a)


def main():
    manifest = json.loads(Path("data/input/fair-2026-10-30/manifest.json").read_text())
    cases = {r["case_id"]: r for r in manifest["samples"]}
    speech_seconds = sum(r["duration"] for r in cases.values() if r["group"] != "silence")
    summaries, details = [], []
    for folder in sorted(ROOT.iterdir()):
        if not (folder / "info.json").exists():
            continue
        info = json.loads((folder / "info.json").read_text())
        process_path = folder / "process.json"
        process = json.loads(process_path.read_text()) if process_path.exists() else {}
        if not info.get("complete") or process.get("exit_code") != 0:
            continue
        rows = [json.loads(line) for line in (folder / "rows.jsonl").read_text().splitlines()]
        totals = defaultdict(float)
        all_totals = defaultdict(float)
        groups = defaultdict(lambda: [0, 0, 0, 0])
        silences, errors, empty_speech, latencies = 0, 0, 0, []
        outputs = defaultdict(set)
        normalized_outputs = defaultdict(set)
        panel_scores = defaultdict(lambda: defaultdict(lambda: [0, 0]))
        speed_ids = set(info["speed_case_ids"])
        speed_audio = sum(cases[key]["duration"] for key in speed_ids)
        speed_times = defaultdict(float)
        for row in rows:
            case = cases[row["case_id"]]
            group = case["group"]
            all_totals[row["repeat"]] += row["seconds"]
            if row["error"]:
                errors += 1
            outputs[row["case_id"]].add(row["text"])
            if group != "silence":
                normalized_outputs[row["case_id"]].add(tuple(tokens(row["text"] or "", group)))
                if row["case_id"] in speed_ids and not re.search(r"\[UNK\]", case["reference"], re.I):
                    panel_error, panel_units = score(case["reference"], row["text"] or "", group)
                    panel_scores[row["repeat"]][group][0] += panel_error
                    panel_scores[row["repeat"]][group][1] += panel_units
            if group != "silence":
                totals[row["repeat"]] += row["seconds"]
                if row["repeat"] == 0:
                    latencies.append(row["seconds"])
                else:
                    speed_times[row["repeat"]] += row["seconds"]
            if row["repeat"] != 0:
                continue
            text = row["text"] or ""
            if group == "silence":
                silences += bool(normalize(text))
                continue
            empty_speech += not bool(normalize(text))
            if re.search(r"\[UNK\]", case["reference"], re.I):
                details.append(dict(config=folder.name, case_id=row["case_id"], group=group,
                    reference=case["reference"], hypothesis=text, errors=None, units=None, rate=None,
                    seconds=row["seconds"], error=row["error"], original=case["original"],
                    audio=case["audio"], source_url=case.get("source_url"),
                    quality_eligible=False, exclusion_reason="reference_contains_UNK"))
                continue
            err, count = score(case["reference"], text, group)
            raw_err, raw_count = score(case["reference"], text, group, False)
            sums = groups[group]
            for i, value in enumerate([err, count, raw_err, raw_count]):
                sums[i] += value
            details.append(dict(config=folder.name, case_id=row["case_id"], group=group,
                reference=case["reference"], hypothesis=text, errors=err, units=count,
                rate=err / count if count else 0, seconds=row["seconds"], error=row["error"],
                original=case["original"], audio=case["audio"], source_url=case.get("source_url"),
                quality_eligible=True, exclusion_reason=None))
        full_seconds = totals[0]
        median = statistics.median(speed_times.values())
        summary = dict(config=folder.name, engine=info["engine"], model=info["model"], device=info["device"],
            dtype=info["dtype"],
            load_seconds=info["load_seconds"], warm_seconds=info["warm_seconds"],
            inference_seconds=full_seconds, full_103_seconds=all_totals[0],
            speed_panel_median_seconds=median, speed_panel_round_seconds=list(speed_times.values()),
            speed_panel_audio_seconds=speed_audio, speed_panel_rtf=median / speed_audio,
            audio_seconds=speech_seconds, rtf=full_seconds / speech_seconds,
            realtime_multiple=speech_seconds / full_seconds, peak_rss_mib=info["peak_rss_mib"],
            p50_seconds=statistics.median(latencies), p95_seconds=float(np.percentile(latencies, 95)),
            errors=errors, empty_speech_outputs=empty_speech, silence_nonempty=silences,
            unstable_cases=sum(len(values) > 1 for values in outputs.values()),
            normalized_unstable_cases=sum(len(values) > 1 for values in normalized_outputs.values()),
            speed_panel_quality={repeat: {g: {"errors": v[0], "units": v[1], "rate": v[0] / v[1]}
                                          for g, v in groups.items()}
                                 for repeat, groups in panel_scores.items()},
            scores={g: {"errors": v[0], "units": v[1], "rate": v[0] / v[1],
                        "raw_rate": v[2] / v[3]} for g, v in groups.items()})
        summary.update(process_wall_seconds=process.get("wall_seconds"),
                       host_busy_samples=process.get("host_busy_samples"),
                       host_sample_count=process.get("host_sample_count"))
        summaries.append(summary)
    (ROOT / "summary.json").write_text(json.dumps(summaries, ensure_ascii=False, indent=2) + "\n")
    paired_intervals(details, cases)
    if details:
        with (ROOT / "cases.csv").open("w") as f:
            writer = csv.DictWriter(f, fieldnames=list(details[0]))
            writer.writeheader()
            writer.writerows(details)
    flat = []
    for row in summaries:
        flat.append({**{k: v for k, v in row.items() if not isinstance(v, (dict, list))},
                     **{g + "_error_rate": row["scores"][g]["rate"] for g in ["zh", "mixed", "en"]}})
    if flat:
        with (ROOT / "summary.csv").open("w") as f:
            writer = csv.DictWriter(f, fieldnames=list(flat[0]))
            writer.writeheader()
            writer.writerows(flat)
    render(summaries, cases)
    print(json.dumps([{k: r[k] for k in ["config", "inference_seconds", "peak_rss_mib", "errors", "scores"]}
                      for r in summaries], ensure_ascii=False, indent=2))


def paired_intervals(details, cases):
    baseline = "sherpa-onnx--sensevoice-int8-2024-07-17--cpu"
    configs = defaultdict(dict)
    for row in details:
        configs[row["config"]][row["case_id"]] = row
    if baseline not in configs:
        return
    result = []
    for group in ["zh", "mixed", "en"]:
        clusters = defaultdict(list)
        for key, case in cases.items():
            if case["group"] == group and not re.search(r"\[UNK\]", case["reference"], re.I):
                clusters[str(case["speaker_id"])].append(key)
        groups = list(clusters.values())
        draws = np.random.default_rng(20261030).integers(0, len(groups), (2000, len(groups)))
        units = np.array([sum(configs[baseline][k]["units"] for k in group_ids) for group_ids in groups])
        for config, rows in configs.items():
            delta = np.array([sum(rows[k]["errors"] - configs[baseline][k]["errors"] for k in ids)
                              for ids in groups])
            boot = delta[draws].sum(axis=1) / units[draws].sum(axis=1)
            result.append(dict(config=config, baseline=baseline, group=group, clusters=len(groups),
                delta_error_rate=float(delta.sum()/units.sum()),
                paired_cluster_bootstrap_95=list(np.quantile(boot, [.025, .975])), replicates=2000))
    (ROOT / "paired-uncertainty.json").write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n")


def decision_lines(summaries, cases):
    if len(summaries) != 20:
        return []
    by_config = {r["config"]: r for r in summaries}
    nano = by_config["fun-asr-nano--fun-asr-nano-2512--cpu"]
    sherpa = by_config["sherpa-onnx--sensevoice-int8-2024-07-17--cpu"]
    sense = by_config["sensevoice--small--cpu"]
    total_hours = sum(r["process_wall_seconds"] for r in summaries) / 3600
    lines = ["## 本轮决定", "",
        f"已完成 6 引擎、20 配置、3260 次正式调用，另有 20 次预热；有效配置的进程运行时间合计约 {total_hours:.2f} 小时，不含下载、排队和废弃重跑。原始录音、参考文本和全部逐条输出均保留", "",
        f"1. 下一步中文／混读的质量主线选 **Fun-ASR-Nano**：这批普通话 CER {nano['scores']['zh']['rate']:.2%}、混读 MER {nano['scores']['mixed']['rate']:.2%}、英文 WER {nano['scores']['en']['rate']:.2%}；100 条约 {nano['inference_seconds']:.1f} 秒，峰值 RSS {nano['peak_rss_mib']/1024:.2f} GiB。在这台 64 GiB Mac 上资源可接受。纯中文与 Paraformer 的差距只有 3 个编辑错误，不称为普遍胜出；选择 Nano 还考虑了英文与混读表现",
        f"2. 快速模式保留 **SenseVoice + sherpa-onnx INT8**：100 条约 {sherpa['inference_seconds']:.1f} 秒，峰值 RSS {sherpa['peak_rss_mib']/1024:.2f} GiB。本批比 FunASR FP32 组合快约 {sense['inference_seconds']/sherpa['inference_seconds']:.1f} 倍、RSS 约为其 {sherpa['peak_rss_mib']/sense['peak_rss_mib']:.0%}，混读和英文分数相同；这是部署组合的收益，不能仅归因为量化",
        "3. Paraformer 保留为中文、较低内存的候选；本批纯英文错误率明显较高，不作为中英文通用默认。Whisper 在 Mac 上优先采用 Metal；若必须使用这条生态，优先保留 turbo Q5 Metal 作为轻量对照，而不是默认用 CPU 跑 large/turbo",
        "4. 不再仅凭 tiny/base 的低资源占用优先选它们：本批中文／混读失误明显，tiny 还出现长串重复。也不因为模型更大就优先 large-v3，其额外成本没有在本批中文结果中换来优势", "",
        "这是一轮短语音工程选型，不是通用榜单。英文总参考仅 340 词，一两个词就能改变名次；中文 CER、混读 MER 也不是语义错误率。同音人名不作为决定性例子。下一步应沿主线验证真实连续口语、VAD／分段和字幕边界，不继续盲目扩充模型数量", "",
        "### 同模型 CPU 与 Metal", "",
        "| whisper.cpp 模型 | CPU 100 条 | Metal 100 条 | 本轮加速 | CPU / Metal 峰值 RSS |",
        "|---|---:|---:|---:|---:|"]
    for model in ["base", "small", "large-v3-turbo-q5_0", "large-v3-turbo", "large-v3"]:
        cpu = by_config[f"whisper-cpp--{model}--cpu"]
        metal = by_config[f"whisper-cpp--{model}--metal"]
        lines.append(f"| {model} | {cpu['inference_seconds']:.2f}s | {metal['inference_seconds']:.2f}s | {cpu['inference_seconds']/metal['inference_seconds']:.1f}× | {cpu['peak_rss_mib']/1024:.2f} / {metal['peak_rss_mib']/1024:.2f} GiB |")
    lines += ["", "CPU 上 turbo Q5 与 F16 权重版速度几乎相同，但 Q5 峰值 RSS 约减半；量化不保证提速。Metal 的 RSS 仍不是完整 GPU 内存统计，设备切换和解码数值差异也可能造成少量文字变化", "",
        "所有方案在至少一个零信号静音对照中产生了文字，因此当前比较的是无额外 VAD 的核心识别配置；不能直接把它当成已完成的连续录音／字幕产品。实际接入应包含活动检测和分段验收", ""]
    return lines


def example_lines(cases):
    configs = [("SenseVoice / FunASR", "sensevoice--small--cpu"),
               ("SenseVoice / sherpa", "sherpa-onnx--sensevoice-int8-2024-07-17--cpu"),
               ("Fun-ASR-Nano", "fun-asr-nano--fun-asr-nano-2512--cpu"),
               ("whisper.cpp turbo Q5 / Metal", "whisper-cpp--large-v3-turbo-q5_0--metal")]
    results = {name: {r["case_id"]: r["text"] for r in map(json.loads, (ROOT / config / "rows.jsonl").read_text().splitlines())
                      if r["repeat"] == 0} for name, config in configs}
    lines = ["## 能直接核对的文字差别", "",
        "以下例子展示混读丢失、英语被改写和共同失败，不用同音人名作为优劣依据。它们用于解释现象，排名仍来自全部有效参考；原始录音和数据集参考未逐条人工复听", ""]
    for case_id in ["ascend-validation-00005", "ascend-test-01019", "ascend-validation-00315"]:
        case = cases[case_id]
        audio = "../" + str(Path(case["original"]).relative_to("data"))
        lines += [f"### {case_id} · [原始录音]({audio})", "", "| 来源 | 原始文字 |", "|---|---|",
                  f"| 参考答案 | {case['reference']} |"]
        for name, _ in configs:
            lines.append(f"| {name} | {results[name][case_id].replace('|', '／')} |")
        lines.append("")
    tiny = [json.loads(line) for line in (ROOT / "faster-whisper--tiny--cpu/rows.jsonl").read_text().splitlines()]
    row = next(r for r in tiny if r["case_id"] == "ascend-test-00812" and r["repeat"] == 0)
    lines += ["tiny 的明显失败例：ascend-test-00812 的参考为「" + cases[row['case_id']]['reference'] +
              "」，输出开头为「" + row['text'][:60] + "……」，随后仍在重复。完整文本见 cases.csv；这类插入会大幅拉高 MER，错误率不等于错误句子的比例", ""]
    return lines


def render(summaries, cases):
    path = Path("data/reports/fair-stt-2026-10-30.md")
    lines = ["# 本机 STT 统一重测", "", "日期：2026-10-30", "",
        f"已完成 {len(summaries)} / 20 配置。性能使用 100 条真人语音（569.686 秒）+ 3 条静音；质量评分使用其中 96 条完整参考，4 条含 [UNK] 的标注统一排除。所有配置使用同一冻结输入；以下结论只限本批样本", "",
        "## 统一条件", "",
        "M4 Max / 64 GiB / macOS 26.3；CPU 4 线程，模型独立进程顺序运行。音频统一为 16 kHz 单声道 PCM16，再预读 float32 数组；无额外 VAD、降噪、热词和人工语言提示。Whisper beam=5、temperature=0、不沿用上一条上下文；Nano 禁用随机采样", "",
        "每配置一次加载、独立样本预热，全量 103 条跑一轮；再对固定 20 条（8 中文/8 混读/4 英文）做三轮测速。主表耗时是全量 100 条真人语音的识别累计，排除加载、预热和静音；重复测速中位数另列。CPU 与 Metal 分表，精度不同是部署方案差异，不据此隔离量化或后端贡献", "",
        "## 样本覆盖", "",
        "| 场景 | 条数 | 说话人 | 时长 |", "|---|---:|---:|---:|",
        "| AISHELL-1 普通话 | 40 | 20 | 192.266 秒 |",
        "| ASCEND 中英混读 | 40 | 5 | 247.890 秒 |",
        "| LibriSpeech clean test 英文 | 20 | 20 | 129.530 秒 |",
        "| 人工生成零信号 | 3 | — | 3/10/25 秒 |", "",
        "保留原始录音、参考 TXT、统一输入和来源/哈希。抽样在模型推理前固定；ASCEND 含 test/validation，未训练或调参。参考答案来自数据集，未逐条人工复听。核对输出时发现 4 条 ASCEND 标注含 [UNK]，按参考文本是否含该标记统一排除所有模型的准确率评分，仍保留原音、输出与耗时；因此质量分母为中文 40 / 混读 36 / 英文 20。自然长音频、会议远场、噪声和广泛口音不在本轮覆盖范围；没有把短句拼接冒充连续录音。100 条逐段调用的耗时不能直接等比例推算成一段连续长视频的耗时", "",
        "## 质量与速度", "",
        "错误率越低越好：中文 CER；混读 MER 为中文按字、英文按词；英文 WER。均按总编辑错误数/总参考单位微平均。规范化统一繁简、数字、大小写、标点；未做繁简/数字转换的分数在 summary.json 中。三种计分单位不同，不合并成一个总准确率。同音人名仍按标准计分，业务上可低权重看待", ""]
    lines[6:6] = decision_lines(summaries, cases)
    for device, title in [("cpu", "CPU 同条件"), ("metal", "Metal 本机加速（单列）")]:
        lines += [f"### {title}", "", "| 配置 | 精度 | 中文 CER | 混读 MER | 英文 WER | 100 条耗时 | 实时倍速 | 峰值 RSS |",
                  "|---|---|---:|---:|---:|---:|---:|---:|"]
        for row in sorted([r for r in summaries if r["device"] == device], key=lambda r: r["inference_seconds"]):
            scores = row["scores"]
            lines.append(f"| {row['engine']} / {row['model']} | {row['dtype']} | {scores['zh']['rate']:.1%} | {scores['mixed']['rate']:.1%} | {scores['en']['rate']:.1%} | {row['inference_seconds']:.2f}s | {row['realtime_multiple']:.1f}× | {row['peak_rss_mib']/1024:.2f} GiB |")
        lines.append("")
    if len(summaries) == 20:
        lines += example_lines(cases)
    lines += ["## 加载、延迟、稳定性", "",
        "加载时间含后端导入/初始化及适配器自身校验，不含下载；是当前缓存与系统状态下的测量，不是清空系统页缓存的冷启动基准。RSS 为进程峰值，包含运行时、预读音频和初始化瞬时内存；Mac 统一内存下不能把 RSS 当作完整 GPU 显存统计", "",
        "| 配置 | 加载 | 预热 | 单条 P50 / P95 | 20 条测速三轮范围（中位数） | RTF（20 条） | 失败调用 / 空白语音 | 静音出字 | 重复变化：原文 / 规范化 |",
        "|---|---:|---:|---:|---:|---:|---:|---:|---:|"]
    for row in summaries:
        rounds = row['speed_panel_round_seconds']
        lines.append(f"| {row['config']} | {row['load_seconds']:.2f}s | {row['warm_seconds']:.2f}s | {row['p50_seconds']:.2f} / {row['p95_seconds']:.2f}s | {min(rounds):.2f}–{max(rounds):.2f}s（{row['speed_panel_median_seconds']:.2f}s） | {row['speed_panel_rtf']:.3f} | {row['errors']} / {row['empty_speech_outputs']} | {row['silence_nonempty']}/3 | {row['unstable_cases']}/20 / {row['normalized_unstable_cases']}/20 |")
    lines += ["", "RTF = 识别耗时 / 音频时长，越小越快；P50/P95 是全量质量轮整条音频完成转写的耗时分布，受音频长度影响，不是流式首字延迟。失败调用按全量轮+三轮测速统计（每配置 163 次）；静音是三个零信号对照，不代表真实环境噪声；重复输出变化仅检查固定 20 条", "",
        "## 重要修正与边界", "",
        "whisper.cpp 1.8.4 的 [官方源码 whisper_sample_token_topk](https://github.com/ggml-org/whisper.cpp/blob/v1.8.4/src/whisper.cpp#L6502-L6568) 在 beam 分支使用离散分布抽样；temperature=0 也不保证重复调用文本完全一致。本轮保留正式版本实现，不私改上游算法。两个 Whisper 后端设置同名 beam=5，但不代表算法实现完全等价。重复变化分别记录原文和计分规范化后结果；固定 20 条在首轮与后三轮的质量分数保存在 summary.json 的 speed_panel_quality 中（含 UNK 的一条同样不计质量，实际 19 条），用于观察运行波动，不能择优挑一轮作为主表", "",
        "这是共享桌面实测，未关闭用户其他应用。发现第一次 large-v3 运行期间外部负载明显升高后，仅停止本测试并归档该次不完整结果，重新完整运行；sherpa 初次 worker 存在无关 torch 导入，也已修复并完整重跑。两份废弃记录不进入主表。重启后的配置增加开跑前负载门槛和每 5 秒主机负载记录，前七个已完成配置没有追溯补造监控。summary.json 保留可用监控样本数/高负载样本数（整机 CPU ≥85% 或 load1 ≥32）；短暂干扰与缓存/温控仍可能影响速度，应结合三轮范围解读，不能把微小耗时差异当作硬件隔离实验结论", "",
        "Metal 的 base/small/Q5 初次完成全部调用后，在退出阶段触发 GGML 资源释放断言；测试入口补充显式 whisper_free 后，将三组原记录归档并完整重跑。正式汇总只接收进程 exit_code=0 且记录完整的配置。修复发生在计时和峰值采集后，不改变识别参数；已成功退出的 CPU 结果仍有效。\n\n旧 faster-whisper large/turbo 的中止不能判定为推理慢：检查缓存时缺少完整 model.bin，只有配置与 .incomplete。本轮补齐权重并离线运行。新大权重经 SHA256 核验；whisper.cpp large/turbo/Q5 使用官方源权重和官方转换/量化工具生成，结果与固定 HF 发布版字节完全一致", "",
        "Whisper.cpp 使用安装的 1.8.4 动态库常驻加载，避免 CLI 每条重启。没有额外逐字对齐、分句字幕或说话人分离，因此本表不评价字幕时间戳。公开语料可能存在训练覆盖或基准适配，100 条不能代表所有应用，也不应把很小差距视为普遍优劣", "",
        "## 可复核产物", "",
        "- [全量汇总 CSV](../outputs/fair-2026-10-30/summary.csv)",
        "- [逐条原文、模型输出、错误率与原始音频路径 CSV](../outputs/fair-2026-10-30/cases.csv)",
        "- [汇总 JSON：重复测速三轮、原始分数等](../outputs/fair-2026-10-30/summary.json)",
        "- [相对 sherpa 的成对不确定性](../outputs/fair-2026-10-30/paired-uncertainty.json)：按说话人进行 2000 次 cluster bootstrap，负差值为错误率降低；仅反映本批样本的抽样波动，不包含完整的解码运行波动，也不能消除公开集偏差",
        "- [冻结物料清单](../input/fair-2026-10-30/manifest.json)",
        "- [物料完整性审计](../outputs/fair-2026-10-30/input-audit.json)：原始/预处理文件哈希、参考 TXT、格式、时长与去重",
        "- [配置与输出完整性审计](../outputs/fair-2026-10-30/audit.json)：20 配置、相同输入和调用顺序、3260 次调用、汇总与明细一致",
        "- [逐条音频与答案入口](../input/fair-2026-10-30/README.md)",
        "- [进程状态及失败记录](../outputs/fair-2026-10-30/status.json)",
        "- 每配置目录保留 info.json、rows.jsonl、process.log、process.json；完整 103 条总耗时与静音原始输出可查", "",
        "## 来源", "",
        "- [AISHELL-1](https://www.openslr.org/33/)：Apache 2.0；[取样镜像](https://huggingface.co/datasets/TwinkStart/AISHELL-1)",
        "- [ASCEND 官方数据卡](https://huggingface.co/datasets/CAiRE/ASCEND)：CC-BY-SA 4.0",
        "- [LibriSpeech](https://www.openslr.org/12/)：CC BY 4.0；[取样仓库](https://huggingface.co/datasets/openslr/librispeech_asr)",
        "- [faster-whisper](https://github.com/SYSTRAN/faster-whisper)、[whisper.cpp](https://github.com/ggml-org/whisper.cpp)", ""]
    path.write_text("\n".join(lines))


if __name__ == "__main__":
    main()
