"""配音场景的基础人声：不用自己的声音，给解说、播报、有声书、角色台词这类场景准备一套现成的参考声音

几种来源，都存成约 10 秒的参考录音 + 文字，之后统一走克隆（同一个声音读什么都稳定）：
- 情绪：CSEMOTIONS（阿里 Marco-Voice，10 位专业配音演员 × 7 种情绪，Apache 2.0，HF ATH-MaaS/CSEMOTIONS），
  克隆会把参考里的情绪一起带过去，愤怒、悲伤、害怕这类台词就拿同情绪的参考；只下了第 0、7 两片（female001/002、male004/005）
- 影视：InstructTTSEval 中文集（1000 段影视剧、节目片段，每段配角色描述，HF CaasiHUANG/InstructTTSEval 的 zh.parquet），
  补童声、长者、播音这些前面没有的；片段原声带背景，参考没那么干净
- 真人：MSceneSpeech（专业配音演员按聊天、新闻、客服、讲故事四种场景录的普通话，https://speechai-demo.github.io/MSceneSpeech/，
  HF 镜像 malaysia-ai/MsceneSpeech 的 MsceneSpeech_audio.zip + data/train-*.parquet），每人挑一句约 10 秒的
- 设计：Qwen3-TTS VoiceDesign 按文字描述造角色声。设计模型每次生成音色都不一样，社区通行做法是先设计一段存下来，
  再拿它当参考录音给 Base 模型克隆（QwenLM/Qwen3-TTS 讨论 #279、HaujetZhao/Qwen3-TTS-GGUF 的 42-Inference-Design.py）

数据集放在 .temp/data/ 下：msscene/（解压的 mp3 和 train.parquet）、csemotions/train-0.parquet 和 train-7.parquet、instructtts/zh.parquet。
声音设计要 MLX 环境，其余要 pyarrow（主环境）：
  HF_HUB_OFFLINE=1 .temp/playground/mlx-stt/.venv/bin/python scripts/research/tts/scene_voices.py design
  .venv/bin/python scripts/research/tts/scene_voices.py real emotion drama config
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


# 情绪：说话人、情绪、要读的台词；参考取这个人这种情绪里最接近 10 秒的一句
EMOTION = [
    dict(key="angry", name="愤怒对峙", speaker="male005", emotion="angry", text="你给我站住！今天不把话说清楚，谁也别想离开这里！"),
    dict(key="sad", name="悲伤告别", speaker="female001", emotion="sad", text="对不起，我答应过要陪你看完这场雪的，可是我好像，等不到那一天了。"),
    dict(key="fearful", name="恐怖故事", speaker="female001", emotion="fearful", text="门外的脚步声越来越近，可这栋楼里，明明只住着我一个人。"),
    dict(key="playful", name="俏皮撒娇", speaker="female002", emotion="playfulness", text="嘿嘿，你猜我在你书包里藏了什么？不告诉你，自己找吧！"),
    dict(key="surprise", name="震惊反转", speaker="male005", emotion="surprise", text="什么？你说他就是当年救了我的那个人？这怎么可能！"),
]

# 影视：InstructTTSEval 的片段编号、要读的台词；数据集原文有错字（「歪把子」写成「歪白的」、「边疆行」写成「滨江行」），
# 参考文字改用本机 stt（Qwen3-ASR）转写
DRAMA = [
    dict(key="girl-kid", name="小女孩", id="zh_35", text="妈妈妈妈，你快来看呀，小猫咪把我的毛线球全都弄乱啦！"),
    dict(key="boy-kid", name="小男孩", id="zh_39", text="等我长大了，我要开一家全世界最大的糖果店，天天请大家吃糖！"),
    dict(key="elder", name="威严长者", id="zh_46", text="当年我们在这片土地上流过血、拼过命，今天的好日子来之不易啊。"),
    dict(key="documentary", name="纪录片旁白", id="zh_461", text="一九三五年的冬天，红军穿过茫茫雪山，在这片荒原上留下了一串深深的足迹。"),
    dict(key="anchor", name="节目播音", id="zh_117", text="欢迎收看本期《美食之旅》，今天我们将走进川西，探访一道百年老店的招牌菜。"),
    dict(key="host-female", name="旅行主持", id="zh_349", text="大家好，现在我们来到了海拔三千米的雪山脚下，一起去看看这里的日出吧！"),
]


def convert(data: bytes, target: Path):
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", "pipe:0", "-ac", "1", "-ar", "24000", str(target)], input=data, check=True)


def emotion():
    import io

    import pyarrow.parquet as pq
    import soundfile as sf

    rows = [row for name in ["train-0", "train-7"] for row in pq.read_table(ROOT / f".temp/data/csemotions/{name}.parquet").to_pylist()]
    for voice in EMOTION:
        pool = [row for row in rows if row["speaker"] == voice["speaker"] and row["emotion"] == voice["emotion"]]
        best = min(pool, key=lambda row: abs(sf.info(io.BytesIO(row["audio"]["bytes"])).duration - 10))
        convert(best["audio"]["bytes"], OUT / f"{voice['key']}.wav")
        voice.update(prompt_text=best["text"], source=f"CSEMOTIONS {voice['speaker']} · {voice['emotion']}")


def drama():
    import pyarrow.parquet as pq

    table = {row["id"]: row for row in pq.read_table(ROOT / ".temp/data/instructtts/zh.parquet", columns=["id", "text", "DSD", "reference_audio"]).to_pylist()}
    for voice in DRAMA:
        import json

        row = table[voice["id"]]
        target = OUT / f"{voice['key']}.wav"
        convert(row["reference_audio"]["bytes"], target)
        heard = json.loads(subprocess.run(["stt", "transcribe", "--json", str(target)], capture_output=True, text=True, check=True).stdout)["text"]
        voice.update(prompt_text=heard.replace("\n", ""), source=f"InstructTTSEval {voice['id']}：{row['DSD']}")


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
    # 情绪和影视的参考文字来自数据集，要先跑过 emotion、drama 这两步（同一次运行里）
    cases = []
    for voice in REAL + DESIGN + EMOTION + DRAMA:
        source = voice.get("source") or f"Qwen3-TTS 声音设计：{voice['instruct']}"
        cases.append(dict(id=voice["key"], name=voice["name"], source=source, prompt=str((OUT / f"{voice['key']}.wav").relative_to(ROOT)),
                          prompt_text=voice["prompt_text"], text=voice["text"]))
    conf = dict(groups=[dict(key="scene", name="配音场景", look="每个声音读一句自己场景的台词：字说对、像参考声音、听着符合场景", cases=cases)])
    header = "# 配音场景：现成的基础人声（真人配音演员 + 声音设计）各读一句场景台词，由 scripts/research/tts/scene_voices.py 生成，别手改\n"
    (ROOT / "configs/tts/scene.yaml").write_text(header + yaml.safe_dump(conf, allow_unicode=True, sort_keys=False, width=1000))


if __name__ == "__main__":
    OUT.mkdir(parents=True, exist_ok=True)
    steps = sys.argv[1:] or ["real", "emotion", "drama", "config"]
    for step in steps:
        globals()[step]()
