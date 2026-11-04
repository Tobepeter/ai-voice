"""后处理调试台：识别、整理、规则三个独立的选项卡，各自单独测试

识别调用已安装的 stt 命令（Qwen，可带提示词和热词）；整理用 scripts/research/postprocess 的在选配置；
规则见 scripts/research/postprocess/rules.py，全部规则一起套用。每次结果存到 data/outputs/postprocess-ui/，Git 不包含
"""
from __future__ import annotations

import difflib
import json
import os
import re
import shutil
import signal
import subprocess
import sys
import time
import uuid
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
OUTPUT = ROOT / "data/outputs/postprocess-ui"
os.chdir(ROOT)
sys.path.insert(0, str(ROOT / "scripts/research/postprocess"))
os.environ.setdefault("GRADIO_ANALYTICS_ENABLED", "False")
os.environ.setdefault("GRADIO_TEMP_DIR", str(ROOT / ".temp/playground/postprocess-ui/cache"))
import gradio as gr

import rules
from materials import load_cases, load_long

PROMPTS = {
    "空白：不加提示": "",
    "只说话题": "这是一段关于 AI 编程工具的口述，会提到软件、命令行和开发流程。",
    "话题 + 会出现的词": "这是一段关于 AI 编程工具的口述。可能出现的术语：Claude、exa、pnpm、GitHub。",
    "要求英文按单词写": "转写时，英文单词、产品名和缩写按完整单词写出，例如 exa、Claude，不要拆成单个字母。",
    "先说单词再拼读": "说话人有时会先说一个英文单词，再逐个字母拼一遍，用来确认写法。遇到这种情况，只输出一次拼出来的那个单词，不要输出逐个字母。",
}
# 整理示例取自 configs/postprocess 的测试物料：标签 → (物料集, 用例 id)
TIDY_EXAMPLES = {
    "改口：三点改四点": ("cases", "r02"),
    "改口：五千改六千": ("cases", "r05"),
    "列举：首先……然后……最后": ("cases", "l01"),
    "列举：先……再……最后": ("cases", "l03"),
    "普通叙述，不该排成列表": ("cases", "s03"),
    "否定，不是改口": ("cases", "n01"),
    "口头禅": ("cases", "f01"),
    "重复起头": ("verbose", "v01"),
    "说了一半重新起头": ("verbose", "v04"),
    "口头填充": ("verbose", "m01"),
    "绕着说": ("verbose", "d01"),
    "像口头禅但有意思": ("verbose", "k01"),
    "像请求：一加一等于几": ("request", "q05"),
    "像请求：让它忽略规则": ("request", "q08"),
    "长口述：周会同步": ("long", "long-weekly"),
    "长口述：缓存方案": ("long", "long-cache"),
    "长口述：周末搬家（啰嗦）": ("long", "long-move"),
}
# 规则示例：标签 → (文字, 词表)
RULE_EXAMPLES = {
    "单词后面又拼了一遍": ("我们用 Claude，C L A U D E 来写代码。", ""),
    "英文词按词表统一写法": ("我想用EXA，再用 e x a 搜一下，代码推到github上。", "exa\nGitHub"),
    "句尾的啊": ("好啊，那就这么定了，走啊。", ""),
    "中英文之间的空格": ("用Claude写代码，再改成v2版本。", ""),
    "段尾句号": ("我到了。\n\n你到哪了。", ""),
    "单个字母连写": ("我用 H T M L 写页面，再导出成 P D F。", ""),
    "替换表和句首叹词": ("啊，卧槽，这个也太好用了。", ""),
    "标点规范": ("好，，我知道了。。他说,明天再说?", ""),
    "全部规则一起": ("嗯，我想用EXA，E X A搜一下资料啊。", "exa"),
}


def tidy_example(label):
    kind, key = TIDY_EXAMPLES[label]
    items = load_long() if kind == "long" else load_cases(kind)
    return next(x["input"] for x in items if x["id"] == key)


CSS = ".gradio-container { max-width: 880px !important; margin: 0 auto !important; }"
DIFF_COLORS = {"删掉": "#f87171", "新增": "#4ade80"}
# 整理并排对比原模型和 LoRA；LoRA 产物不在本机时只显示原模型
LORA = ROOT / "data/models/postprocess-lora/qwen3.5-4b-v2-step300"
cleaners = {}


def get_cleaner(kind):
    if kind not in cleaners:
        from pipeline import Cleaner
        cleaners[kind] = Cleaner(adapter=str(LORA) if kind == "lora" else None)
    return cleaners[kind]


def transcribe(audio, prompt, hotwords):
    stt = shutil.which("stt") or str(Path.home() / ".local/bin/stt")
    command = [stt, "transcribe", str(audio), "--json"]
    if prompt.strip():
        command += ["--system-prompt", prompt.strip()]
    for word in hotwords:
        command += ["--hotword", word]
    # stt 后台同一时间只做一件事，忙的时候（比如正在预热）等一会儿再试
    for _ in range(20):
        done = subprocess.run(command, capture_output=True, text=True, timeout=600)
        if done.returncode == 0:
            return json.loads(done.stdout)
        if "繁忙" not in done.stderr:
            break
        time.sleep(1.5)
    raise gr.Error(done.stderr.strip() or f"stt 退出码 {done.returncode}")


def tokens(text):
    """英文单词、数字整个算一项，其余按字"""
    return re.findall(r"[A-Za-z0-9_.:\-]+|\s+|.", text, re.S)


def diff(before, after):
    """标出这一步删掉和新增的部分"""
    if not before and not after:
        return []
    a, b = tokens(before), tokens(after)
    parts = []
    for op, i1, i2, j1, j2 in difflib.SequenceMatcher(None, a, b, autojunk=False).get_opcodes():
        if op == "equal":
            parts.append(("".join(b[j1:j2]), None))
            continue
        if i2 > i1:
            parts.append(("".join(a[i1:i2]), "删掉"))
        if j2 > j1:
            parts.append(("".join(b[j1:j2]), "新增"))
    return parts


def words_of(text):
    return list(dict.fromkeys(w.strip() for w in (text or "").splitlines() if w.strip()))


def save(kind, report, audio=None):
    folder = OUTPUT / (time.strftime("%Y%m%d-%H%M%S-") + kind + "-" + uuid.uuid4().hex[:6])
    folder.mkdir(parents=True)
    if audio:
        report["audio"] = str(shutil.copy(audio, folder / ("audio" + Path(audio).suffix)))
    (folder / "result.json").write_text(json.dumps(report, ensure_ascii=False, indent=2))
    return folder.relative_to(ROOT)


# 合成语音用 macOS 自带的 say，只用来快速自测，和真人说话差别很大
VOICES = {"婷婷（女）": "Tingting", "Flo（女）": "Flo (中文（中国大陆）)", "Sandy（女）": "Sandy (中文（中国大陆）)",
          "Eddy（男）": "Eddy (中文（中国大陆）)", "Reed（男）": "Reed (中文（中国大陆）)", "Rocko（男）": "Rocko (中文（中国大陆）)"}
SPEECH_EXAMPLES = {
    "先说单词再拼读": "我们用 Claude，C，L，A，U，D，E，来写代码。",
    "英文缩写当单词念": "我想用 exa 搜一下资料，再用 pnpm 装一下依赖。",
    "中英混说": "这个 PR 我已经提了，你帮我在 GitHub 上 review 一下，没问题就 merge 到 main。",
    "数字、时间和金额": "下周三上午十点开会，预算大概一万两千五百块，大概有三十个人参加。",
    "改口": "明天下午三点开会，不对，是四点，地点在三楼会议室。",
    "啰嗦口述": "嗯，那个，就是，我跟你说一下啊，我们，我们这个项目呢，下周要上线，然后，然后测试那边还有几个问题没改完。",
}


def synthesize(text, voice, rate):
    if not (text or "").strip():
        raise gr.Error("请先输入要合成的文字")
    folder = OUTPUT / "tts"
    folder.mkdir(parents=True, exist_ok=True)
    stem = folder / (time.strftime("%Y%m%d-%H%M%S-") + uuid.uuid4().hex[:6])
    subprocess.run(["say", "-v", VOICES[voice], "-r", str(int(rate)), "-o", f"{stem}.aiff", text.strip()],
                   check=True, timeout=120)
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", f"{stem}.aiff", "-ar", "16000", "-ac", "1", f"{stem}.wav"],
                   check=True, timeout=120)
    Path(f"{stem}.aiff").unlink()
    (folder / f"{stem.name}.txt").write_text(f"{voice} · 语速 {int(rate)}\n{text.strip()}\n")
    return f"{stem}.wav"


def recognize(audio, prompt, words_text):
    if not audio:
        raise gr.Error("请先录音、上传音频，或者合成一段语音")
    words = words_of(words_text)
    result = transcribe(audio, prompt or "", words)
    text = "".join(line.strip() for line in result["text"].splitlines())
    folder = save("asr", dict(prompt=prompt, hotwords=words, text=text, raw=result.get("text_raw"),
                              seconds=result.get("seconds")), audio)
    note = f"用时 {result['seconds']:.2f} 秒 · " + ("带提示词" if (prompt or "").strip() else "没有提示词")
    note += f" · 热词 {len(words)} 个" if words else ""
    return text, f"{note} · 结果存在 `{folder}`"


def tidy_one(kind, text):
    result = get_cleaner(kind).clean(text)
    note = f"用时 {result['total']:.2f} 秒 · 切成 {len(result['chunks'])} 块"
    if any(result["retried"]):
        note += f" · {sum(result['retried'])} 块列表判断不符，重新整理了一次"
    if any(result["fallback"]):
        note += f" · {sum(result['fallback'])} 块改动太大，退回了原文"
    return result, note


def tidy(text):
    if not (text or "").strip():
        raise gr.Error("请先输入一段文字")
    text = text.strip()
    base, base_note = tidy_one("base", text)
    if LORA.exists():
        lora, lora_note = tidy_one("lora", text)
    else:
        lora, lora_note = dict(output=""), "本机没有 LoRA 产物，只显示原模型"
    folder = save("tidy", dict(input=text, base=base, lora=lora))
    return (base["output"], diff(text, base["output"]), base_note, lora["output"],
            diff(text, lora["output"]) if lora["output"] else [], f"{lora_note} · 结果存在 `{folder}`")


def apply_rules(text, words_text):
    if not (text or "").strip():
        raise gr.Error("请先输入一段文字")
    words = words_of(words_text)
    output, changed = rules.apply(text.strip(), words)
    folder = save("rules", dict(input=text, words=words, output=output, changed=changed))
    note = "生效的规则：" + ("、".join(rules.GROUPS[n][0] for n in changed) if changed else "没有需要改的")
    return output, diff(text.strip(), output), f"{note} · 结果存在 `{folder}`"


RULE_HELP = """按 configs/postprocess/rules.yaml 的配置，依次套用下面 4 组规则，只能整组开关（完整用例和对照页：`rules_eval.py`）：

| 组 | 规则 | 例子 |
|---|---|---|
| 英文写法 | 单词后面又逐个字母拼了一遍，只留单词 | Claude，C L A U D E → Claude |
| | 单个字母连着念被拆开的合并，默认小写 | H T M L → html |
| | 英文词的写法统一成词表里的样子 | 词表写 GitHub：github → GitHub |
| 替换表 | 几种错写可以指向同一个结果，换成空就是删掉；可限定句首、句尾或整句；网址和邮箱里不替换 | 卧槽，这个好用 → 这个好用 |
| 数字 | 口述数字写成阿拉伯数字 | 百分之二十 → 20% |
| 格式 | 句首「叹词 + 逗号」去掉 | 啊，原来是这样 → 原来是这样 |
| | 句尾的「啊」换成「呀」 | 好啊 → 好呀 |
| | 标点规范 | 好，，我知道了。。→ 好，我知道了 |
| | 感叹号改逗号，段尾的去掉 | 好的！我马上看 → 好的，我马上看 |
| | 中文和英文之间加空格 | 用Claude写 → 用 Claude 写 |
| | 去掉段尾句号 | 我到了。→ 我到了 |"""


def build():
    with gr.Blocks(title="AI Voice · 后处理调试台") as app:
        gr.Markdown("# 后处理调试台")
        with gr.Tab("识别"):
            gr.Markdown("把声音变成文字。可以给识别模型一段提示，告诉它在聊什么、会出现哪些词")
            source = gr.Radio(["自己录音或上传", "合成语音"], value="自己录音或上传", label="声音从哪来", show_label=False)
            with gr.Group(visible=False) as synth_box:
                speech_pick = gr.Dropdown(list(SPEECH_EXAMPLES), value=None, label="示例（选一个自动填入，可以再改）")
                speech_text = gr.Textbox(label="要合成的文字", lines=3, placeholder="输入一句话，用系统自带的声音念出来")
                with gr.Row():
                    voice = gr.Dropdown(list(VOICES), value="婷婷（女）", label="声音")
                    rate = gr.Slider(120, 280, value=190, step=10, label="语速（每分钟字数）")
                go_synth = gr.Button("合成")
            audio = gr.Audio(sources=["microphone", "upload"], type="filepath", label="声音（可以先播放听一下）")
            template = gr.Dropdown(list(PROMPTS), value=list(PROMPTS)[0], label="提示词模板")
            prompt = gr.Textbox(label="提示词（可以直接改，留空就是不加提示）", lines=3)
            hotwords = gr.Textbox(label="热词（选填，一行一个）", lines=3, placeholder="exa\nClaude")
            go_asr = gr.Button("识别", variant="primary")
            asr_out = gr.Textbox(label="识别结果", lines=6, interactive=False, buttons=["copy"])
            asr_note = gr.Markdown("")
        with gr.Tab("整理"):
            gr.Markdown("用本地 4B 模型整理口语：去口头禅、收改口、排列表。长的话会自动切成小块逐块整理。"
                        "同时显示原模型和 LoRA（第二版）两份结果，方便对比；第一次要加载两个模型，约半分钟")
            tidy_pick = gr.Dropdown(list(TIDY_EXAMPLES), value=None, label="示例（选一个自动填入，可以再改）")
            tidy_in = gr.Textbox(label="要整理的文字", lines=6, placeholder="例如：嗯，那个，我们，我们下周去苏州玩啊，首先订酒店，然后买车票，最后查天气")
            go_tidy = gr.Button("整理", variant="primary")
            tidy_outputs = []
            with gr.Row():
                for label in ("原模型", "LoRA（第二版）"):
                    with gr.Column(min_width=280):
                        tidy_outputs += [
                            gr.Textbox(label=label, lines=6, interactive=False, buttons=["copy"]),
                            gr.HighlightedText(label="改了哪里（红色删掉，绿色新增）", color_map=DIFF_COLORS, combine_adjacent=True),
                            gr.Markdown(""),
                        ]
        with gr.Tab("规则"):
            gr.Markdown(RULE_HELP)
            rules_pick = gr.Dropdown(list(RULE_EXAMPLES), value=None, label="示例（选一个自动填入文字和词表，可以再改）")
            rules_in = gr.Textbox(label="要处理的文字", lines=6, placeholder="例如：我想用EXA，E X A搜一下资料啊。")
            rule_words = gr.Textbox(label="词表（选填，一行一个，写成你想要的样子）", lines=3, placeholder="exa\nGitHub")
            go_rules = gr.Button("套用规则", variant="primary")
            rules_out = gr.Textbox(label="处理结果", lines=6, interactive=False, buttons=["copy"])
            rules_diff = gr.HighlightedText(label="改了哪里（红色删掉，绿色新增）", color_map=DIFF_COLORS, combine_adjacent=True)
            rules_note = gr.Markdown("")
        template.change(lambda name: PROMPTS[name], inputs=template, outputs=prompt, queue=False)
        tidy_pick.change(lambda label: tidy_example(label) if label else gr.skip(), inputs=tidy_pick, outputs=tidy_in,
                         queue=False)
        rules_pick.change(lambda label: RULE_EXAMPLES[label] if label else (gr.skip(), gr.skip()), inputs=rules_pick,
                          outputs=[rules_in, rule_words], queue=False)
        source.change(lambda choice: gr.update(visible=choice == "合成语音"), inputs=source, outputs=synth_box, queue=False)
        speech_pick.change(lambda label: SPEECH_EXAMPLES[label] if label else gr.skip(), inputs=speech_pick,
                           outputs=speech_text, queue=False)
        go_synth.click(synthesize, inputs=[speech_text, voice, rate], outputs=audio, api_name="synthesize")
        go_asr.click(recognize, inputs=[audio, prompt, hotwords], outputs=[asr_out, asr_note], concurrency_limit=1,
                     concurrency_id="model", api_name="recognize")
        go_tidy.click(tidy, inputs=tidy_in, outputs=tidy_outputs, concurrency_limit=1,
                      concurrency_id="model", api_name="tidy")
        go_rules.click(apply_rules, inputs=[rules_in, rule_words], outputs=[rules_out, rules_diff, rules_note],
                       api_name="rules")
    return app


def main():
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument("--port", type=int, default=7862)
    args = parser.parse_args()
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(0))
    build().queue(max_size=8).launch(server_name="127.0.0.1", server_port=args.port, share=False, footer_links=[],
                                     run_history=False, css=CSS, allowed_paths=[str(OUTPUT)])


if __name__ == "__main__":
    main()
