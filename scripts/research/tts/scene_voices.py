"""配音场景的基础人声：不用自己的声音，给解说、播报、有声书、角色台词这类场景准备一套现成的参考声音

两种来源，都存成约 10 秒的参考录音 + 文字，之后统一走克隆（同一个声音读什么都稳定）：
- 真人：MSceneSpeech（专业配音演员按聊天、新闻、客服、讲故事四种场景录的普通话，https://speechai-demo.github.io/MSceneSpeech/，
  HF 镜像 malaysia-ai/MsceneSpeech 的 MsceneSpeech_audio.zip + data/train-*.parquet），每人挑一句约 10 秒的
- 设计：Qwen3-TTS VoiceDesign 按文字描述造角色声。设计模型每次生成音色都不一样，社区通行做法是先设计一段存下来，
  再拿它当参考录音给 Base 模型克隆（QwenLM/Qwen3-TTS 讨论 #279、HaujetZhao/Qwen3-TTS-GGUF 的 42-Inference-Design.py）

先把数据集解压到 .temp/data/msscene/（audio/MsceneSpeech_audio/*.mp3 和 train.parquet），再在 MLX 环境运行：
  HF_HUB_OFFLINE=1 .temp/playground/mlx-stt/.venv/bin/python scripts/research/tts/scene_voices.py
输出 data/input/tts-eval/scene/refs/（不进 Git）和 configs/tts/scene.yaml（格式同 cases.yaml，每个声音读一句自己场景的台词）
之后：TTS_CASES=configs/tts/scene.yaml TTS_OUT=data/outputs/tts-scene 跑 mlx_run.py 和 score.py
"""
from __future__ import annotations

import subprocess
import sys
from pathlib import Path

import yaml

sys.path.insert(0, str(Path(__file__).parent))
ROOT = Path(__file__).resolve().parents[3]
MSCENE = ROOT / ".temp/data/msscene/audio/MsceneSpeech_audio"
OUT = ROOT / "data/input/tts-eval/scene/refs"

# 真人：文件名、录音里说的话（数据集原文）、要读的台词
REAL = [
    dict(key="news", name="新闻主播", source="MSceneSpeech 新闻稿四·出雲", file="MsceneSpeech_train_news_新闻稿四_出雲_69.mp3",
         prompt_text="遗留下的老厂房注入文化产业的新鲜血液，二十九处工业遗产变身工业展览馆、文化创业产业园等，",
         text="本台消息，今年前三季度，全国新能源汽车产量同比增长百分之三十二，出口量再创历史新高。"),
    dict(key="narrator", name="有声书旁白", source="MSceneSpeech 故事讲述文本四·旁白", file="MsceneSpeech_test_story_故事讲述文本四_旁白_66.mp3",
         prompt_text="老师问。知道农科所的老黄吗？学生们说知道，知道，有名的玉米育种专家。",
         text="那天傍晚，雨下得很大。她撑着伞站在车站门口，看着一辆又一辆公交车开过去，却始终没有等到那个人。"),
    dict(key="storyteller", name="讲故事大叔", source="MSceneSpeech 故事讲述文本二·拨云观星", file="MsceneSpeech_train_story_故事讲述文本二_拨云观星_284.mp3",
         prompt_text="日本三越百货商店开张时，生怕不能引起人们的注意，于是他们特意雇了二十名美女，让她们穿艳光四射的古代和服，",
         text="很久很久以前，在一座大山的深处，住着一位会讲故事的老木匠。每到月圆的晚上，村里的孩子们都会跑来听他讲故事。"),
    dict(key="host", name="直播带货", source="MSceneSpeech 聊天对话二·运动男孩", file="MsceneSpeech_train_chat_聊天对话二_运动男孩_77.mp3",
         prompt_text="恩。如果我们没收到货，那么点击申诉，当天钱就可以返回我们的账户里，",
         text="家人们看过来，这款保温杯今天直播间只要三十九块九，买一送一，库存不多，喜欢的赶紧下单！"),
    dict(key="service", name="客服", source="MSceneSpeech 客服问答三·温婉", file="MsceneSpeech_train_qa_客服问答三_温婉_297.mp3",
         prompt_text="如我想找个保洁的，不知道在哪找，或者想把自己的二手东西去置换，因为我看我们这边分类信息的网站做的也不行，",
         text="您好，很高兴为您服务。您的订单已经发货了，预计明天下午送达，请您保持电话畅通。"),
]

# 设计：描述、设计时读的那句（之后当参考文字）、要读的台词
DESIGN = [
    dict(key="manga", name="漫画解说", instruct="一位三十岁左右的男性解说员，声音低沉有磁性，语速偏快，带一点悬念感，像短视频里的漫画解说",
         prompt_text="大家好，今天给大家解说一部超燃的国漫。故事的主角，是一个被所有人看不起的少年。",
         text="这个少年天生废柴，被全宗门嘲笑了整整三年。可谁也没想到，就在宗门大比那天，他一拳打碎了测试石碑，全场瞬间安静了。"),
    dict(key="trailer", name="预告片", instruct="一位中年男性，声音浑厚低沉、气势很足，语速缓慢，像电影预告片的旁白",
         prompt_text="在这个世界上，有些故事注定要被铭记，有些人注定要成为传奇。",
         text="这个夏天，一场跨越千年的约定即将揭晓。七月十五日，全国影院，敬请期待。"),
    dict(key="girl", name="元气少女", instruct="一位十六七岁的少女，声音清脆甜美，语气活泼元气，语速偏快，像动画里的女主角",
         prompt_text="早上好呀！今天天气超级好，我们一起去公园玩吧，我还带了好多好吃的哦！",
         text="哇，今天的蛋糕也太好看了吧！我能先拍张照片再吃吗？就一张，真的就一张！"),
    dict(key="boy", name="热血少年", instruct="一位十七八岁的少年，声音明亮有力，语气坚定热血，像动画里的男主角",
         prompt_text="我一定会变得更强的！总有一天，我要让所有人都知道我的名字！",
         text="我才不会放弃！就算倒下一百次，我也要站起来一百零一次！这一次，我一定要赢！"),
    dict(key="villain", name="反派大叔", instruct="一位四十多岁的男性反派，声音低沉沙哑，语速缓慢，带着冷笑和压迫感",
         prompt_text="年轻人，你很有勇气。可惜啊，勇气这种东西，在我面前一文不值。",
         text="呵呵，你以为你逃得掉吗？这座城里的每一条路，都在我的掌控之中。"),
    dict(key="grandma", name="慈祥奶奶", instruct="一位七十岁左右的老奶奶，声音慈祥温和，语速缓慢，带一点沙哑",
         prompt_text="乖孙子，快过来坐，奶奶给你煮了你最爱吃的饺子，趁热吃啊。",
         text="孩子啊，做事情不要急，一步一步来，慢慢就都好了。"),
]


def real():
    for voice in REAL:
        target = OUT / f"{voice['key']}.wav"
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(MSCENE / voice["file"]), "-ac", "1", "-ar", "24000", str(target)], check=True)


def design():
    import numpy as np
    from mlx_audio.audio_io import write
    from mlx_audio.tts.utils import load_model
    from mlx_run import MODELS, snapshot

    spec = MODELS["qwen3-design"]
    model = load_model(snapshot(spec["repo"], spec["revision"]))
    for voice in DESIGN:
        pieces = [np.array(result.audio) for result in model.generate_voice_design(text=voice["prompt_text"], instruct=voice["instruct"], language="Chinese")]
        write(str(OUT / f"{voice['key']}.wav"), np.concatenate(pieces), model.sample_rate)
        print("design", voice["key"], flush=True)


def config():
    cases = []
    for voice in REAL + DESIGN:
        source = voice.get("source") or f"Qwen3-TTS 声音设计：{voice['instruct']}"
        cases.append(dict(id=voice["key"], name=voice["name"], source=source, prompt=str((OUT / f"{voice['key']}.wav").relative_to(ROOT)),
                          prompt_text=voice["prompt_text"], text=voice["text"]))
    conf = dict(groups=[dict(key="scene", name="配音场景", look="每个声音读一句自己场景的台词：字说对、像参考声音、听着符合场景", cases=cases)])
    header = "# 配音场景：现成的基础人声（真人配音演员 + 声音设计）各读一句场景台词，由 scripts/research/tts/scene_voices.py 生成，别手改\n"
    (ROOT / "configs/tts/scene.yaml").write_text(header + yaml.safe_dump(conf, allow_unicode=True, sort_keys=False, width=1000))


if __name__ == "__main__":
    OUT.mkdir(parents=True, exist_ok=True)
    steps = sys.argv[1:] or ["real", "design", "config"]
    for step in steps:
        globals()[step]()
