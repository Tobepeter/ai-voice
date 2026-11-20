"""配音场景的基础人声：不用自己的声音，给解说、播报、有声书、角色台词这类场景准备一套现成的参考声音

几种来源，都存成约 10 秒的参考录音 + 文字，之后统一走克隆（同一个声音读什么都稳定）：
- 情绪：CSEMOTIONS（阿里 Marco-Voice，10 位专业配音演员 × 7 种情绪，Apache 2.0，HF ATH-MaaS/CSEMOTIONS），
  克隆会把参考里的情绪一起带过去，愤怒、悲伤、害怕这类台词就拿同情绪的参考；只下了第 0、7 两片（female001/002、male004/005）
- 影视：InstructTTSEval 中文集（1000 段影视剧、节目片段，每段配角色描述，HF CaasiHUANG/InstructTTSEval 的 zh.parquet），
  补童声、长者、播音这些前面没有的；片段原声带背景，参考没那么干净
- 短视频：抖音、剪映上常见的配音风格（解说、情感、活力、特色、方言几类，分类和每类的用途照剪映 AI 配音教程整理，
  如 flowpixai.com 的《抖音AI配音名字大全》）。剪映的音色是它家产品不直接用，按风格描述用 Qwen3-TTS 声音设计造同类声音，台词照抖音常见文案写
- 搞笑角色：短视频里最常用的「梗声」（猴哥、海绵宝宝、熊二、皇阿玛、如来佛祖、那英这类）都是剪映找版权方授权的角色或名人音，
  猴哥 2026-09 还下架过；不克隆具体真人和具体角色的配音演员，只按这些梗声的特点写描述，设计同类型的声音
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


# 短视频：同「设计」，描述照剪映各类音色的说明写，台词照抖音常见文案的开头写
SHORT = [
    dict(key="dy-movie", name="影视解说", instruct="一位二十多岁的男性解说员，声音低沉平稳、有磁性，语速适中偏快，咬字清晰，带一点讲故事的氛围感，像短视频里的电影解说",
         prompt_text="今天给大家讲一部冷门高分电影，看完之后我整整三天没缓过来。故事要从一个普通的雨夜说起，主角在回家的路上，捡到了一部不属于自己的手机。",
         text="注意看，这个男人叫小帅。他刚下班回到家，就发现自己的床上，躺着一个和他长得一模一样的人。"),
    dict(key="dy-science", name="知识科普", instruct="一位三十岁左右的男性，声音明亮清晰，语气自信有条理，语速偏快，像短视频里的知识科普博主",
         prompt_text="很多人都不知道，我们每天喝的白开水，其实也有讲究。喝得太快、太烫或者一次喝太多，都会给身体带来负担。今天就用一分钟给你讲明白。",
         text="如果你每天坚持走一万步，持续三十天，你的身体会发生什么变化？答案可能和你想的不一样。"),
    dict(key="dy-tutorial", name="知性教程", instruct="一位二十多岁的女性，声音清晰明亮，咬字非常清楚，语气耐心亲切，像短视频里讲教程的知性女声",
         prompt_text="今天教大家一个超实用的小技巧，学会了能省下不少时间。全程只需要一部手机，不用下载任何软件，跟着我一步一步来就可以了。",
         text="手机内存总是不够用？三步教你清出二十个G。第一步，打开设置，找到存储空间。"),
    dict(key="dy-gossip", name="娱乐八卦", instruct="一位二十多岁的女性，声音甜亮，语气夸张八卦，语速快，像短视频里聊娱乐圈的博主",
         prompt_text="姐妹们，今天这个瓜真的太大了，我吃了一晚上都没吃完。事情是这样的，某位顶流昨晚突然发了一条微博，评论区直接炸了。",
         text="这可能是娱乐圈连科学都无法解释的五大不倒人设，第三个真的让人意想不到。"),
    dict(key="dy-radio", name="情感电台", instruct="一位二十多岁的女性，声音温柔舒缓，带一点气声，语速缓慢，像深夜情感电台的女主播",
         prompt_text="晚上好，又到了一天中最安静的时候，今天想和你聊聊关于放下。",
         text="后来我才明白，有些人只能陪你走一段路。不是不爱了，只是刚好走到了路口。"),
    dict(key="dy-bedtime", name="睡前故事", instruct="一位年轻女性，声音轻柔甜美，语速很慢，语气温暖，像给小朋友讲睡前故事的妈妈",
         prompt_text="宝贝，闭上眼睛，妈妈给你讲一个小兔子的故事好不好？小兔子有一对长长的耳朵，它最喜欢在月亮底下，数天上的星星。",
         text="从前，在一片大森林里，住着一只爱做梦的小熊。每天晚上，它都会抱着月亮睡觉。"),
    dict(key="dy-healing", name="治愈男声", instruct="一位二十多岁的男性，声音温暖柔和，语速偏慢，语气真诚，像情感电台里的治愈系男主播",
         prompt_text="累了的话，就停下来歇一歇吧，没有人规定你必须一直往前跑。今晚就好好睡一觉，明天醒来，又是全新的一天。",
         text="你不用活成别人期待的样子。慢慢来，你想要的，岁月都会给你。"),
    dict(key="dy-game", name="游戏解说", instruct="一位二十岁左右的男性，声音阳光有朝气，语速很快，情绪激动亢奋，像短视频里的游戏解说",
         prompt_text="兄弟们，今天这把真的太刺激了，我差点就把手机给扔了。开局就被对面三个人围着打，我残血跑了半张地图，最后居然翻盘了！",
         text="兄弟们注意看，残血反杀！一打三！这波操作我能吹一年！"),
    dict(key="dy-funny", name="搞笑吐槽", instruct="一位二十多岁的男性，声音有喜剧感，语调起伏很大，语气夸张又带点无奈，像短视频里的搞笑吐槽博主",
         prompt_text="家人们谁懂啊，我今天又被我妈给整无语了。我就在沙发上躺了五分钟，她非说我从早上躺到了现在，还说我是家里最懒的人。",
         text="我妈说我再玩手机就把手机没收。我说行，然后她拿着我的手机刷了一晚上短视频。"),
    dict(key="dy-suspense", name="悬疑故事", instruct="一位中年男性，压低嗓音，声音低沉神秘，语速缓慢，带着紧张感，像短视频里讲悬疑恐怖故事的主播",
         prompt_text="接下来这个故事，建议你不要在晚上一个人听。这是一位网友的亲身经历，直到今天，他都不敢一个人走那条小路。",
         text="凌晨三点，他听到有人在敲门。可是他住在二十八楼，而敲门声，是从窗户外面传来的。"),
    dict(key="dy-finance", name="财经大叔", instruct="一位四十多岁的男性，声音成熟稳重、有磁性，语速适中，语气笃定，像短视频里讲财经商业的博主",
         prompt_text="今天我们来聊一个很多人关心的问题，普通人到底该怎么理财。先说结论，别急着追热点，先把应急的钱留够，再谈投资。",
         text="一家年入百亿的公司，为什么突然就倒下了？背后的原因，值得每个创业者警惕。"),
    dict(key="dy-food", name="美食探店", instruct="一位二十岁出头的女性，声音甜美活泼，语气兴奋夸张，语速偏快，像短视频里的美食探店博主",
         prompt_text="哇，今天发现了一家宝藏小店，排队排了一个小时！老板是一对老夫妻，每天只卖两百份，卖完就关门，真的太好吃了！",
         text="这家藏在巷子里的面馆，开了整整三十年。一口下去，汤底鲜到眉毛都要掉了！"),
    dict(key="dy-pet", name="萌宠内心戏", instruct="一个小孩子的声音，奶声奶气，语气傲娇又可爱，像短视频里给小猫配的内心独白",
         prompt_text="哼，本喵才不想理你呢，除非你给我开一个罐头。两个也行，三个更好，开完罐头记得给本喵挠挠下巴哦。",
         text="铲屎的又在看别的猫的视频了，本喵生气了，今晚就把他的拖鞋藏起来！"),
    dict(key="dy-dongbei", name="东北老铁", instruct="一位三十多岁的东北男性，说话带浓重的东北口音，语气豪爽幽默，像短视频里的东北段子手",
         prompt_text="哎呀妈呀，老铁们，今天这事儿整得我都不会了。我那老舅上我家串门，非得让我陪他喝两盅，这一喝就整到半夜了。",
         text="老铁们，今儿个咱整点硬菜，锅包肉！这玩意儿外酥里嫩，贼拉香！"),
    dict(key="dy-sichuan", name="四川话", instruct="一位三十岁左右的四川女性，说话带浓重的四川口音，语气泼辣幽默，像短视频里讲四川话的博主",
         prompt_text="哎呀，你们晓得不嘛，今天我遇到了一个好耍的事情。我在楼下买菜，那个老板硬是要多送我一把葱，说我长得乖。",
         text="巴适得板！这碗担担面，麻辣鲜香，吃了一碗还想再来一碗！"),
]


# 搞笑角色：同「短视频」，描述只写声音特点，不写具体人名、角色名
MEME = [
    dict(key="meme-monkey", name="猴王", instruct="一位年轻男性，声音尖亮高亢、带点沙哑，语速很快，语气调皮又狂傲，像神话动画里的猴王",
         prompt_text="哈哈哈，俺老孙来也！什么妖魔鬼怪，统统吃俺一棒！你们这些小妖，还不快快现出原形！",
         text="呔！你这泼猴，又在偷看俺的手机！看俺七十二变，变成一条狗，把你的作业全吃了！"),
    dict(key="meme-cartoon", name="卡通傻乐", instruct="一位卡通角色，声音又尖又高、鼻音很重，语气傻乐亢奋，说话时常带笑声，像美国动画片里乐天的卡通主角",
         prompt_text="我准备好了！我准备好了！今天又是美好的一天，我要去上班啦，哈哈哈哈！",
         text="早上好呀！我准备好了！今天的我，一定是全世界最棒的打工人！哈哈哈哈！"),
    dict(key="meme-bear", name="憨憨熊", instruct="一个憨厚的卡通大熊，声音低沉粗厚、慢吞吞的，带浓重的东北口音，语气憨憨傻傻，像国产动画里的熊",
         prompt_text="俺可不想离开这片森林，这里有蜂蜜，还有俺的好朋友，俺哪儿也不去。",
         text="俺就吃一口，就一口！哎呀妈呀，这蜂蜜也太好吃了，俺又吃了一罐。"),
    dict(key="meme-emperor", name="威严皇帝", instruct="一位五十多岁的男性，声音浑厚威严，语速缓慢，拖着长音，像古装剧里的皇帝",
         prompt_text="朕今日心情甚好，众爱卿平身吧。有事启奏，无事退朝。",
         text="朕批准了，今天谁也不许加班。谁要是敢在群里发工作消息，拖出去，罚他请全组喝奶茶。"),
    dict(key="meme-buddha", name="佛祖慢腔", instruct="一位老年男性，声音深沉空灵、带回响感，语速非常缓慢，语气平和慈悲，像神话剧里的佛祖",
         prompt_text="阿弥陀佛，凡事皆有因果，施主不必执着，放下便是。",
         text="施主，你已经连续熬夜七天了。放下手机吧，回头是床。"),
    dict(key="meme-princess", name="格格撒娇", instruct="一位十几岁的少女，声音娇嗲清脆，语气撒娇又任性，像古装剧里娇蛮的小格格",
         prompt_text="皇阿玛，人家不嘛，人家就要出宫去玩，你就答应我嘛！",
         text="哼，你今天要是不给我买那杯奶茶，我就不理你了，一整天都不理你！"),
    dict(key="meme-auntie", name="东北大姐", instruct="一位五十岁左右的东北女性，嗓门很大、声音洪亮爽朗，带浓重的东北口音，语气直爽豪横，像短视频里说话很冲的东北大姐",
         prompt_text="哎呀妈呀，你这孩子咋回事儿呢！跟你说了多少遍了，天冷多穿点儿，你就是不听！",
         text="咋的，你瞅啥？瞅你咋的！这菜都凉了还不赶紧吃，一会儿我给你热第三遍啊！"),
    dict(key="meme-crosstalk", name="相声捧哏", instruct="一位四十多岁的男性，声音圆润、带天津口音，语速轻快、抑扬顿挫，语气幽默调侃，像相声演员在说单口",
         prompt_text="各位观众，今儿个咱不说别的，就说说这年轻人上班这点事儿，那可太有意思了。",
         text="您说这年轻人，上班第一件事干嘛？打卡！第二件事呢？摸鱼！第三件事呢？等下班！"),
    dict(key="meme-henan", name="河南话", instruct="一位三十多岁的河南男性，说话带浓重的河南口音，语气憨厚实在、带点幽默，像短视频里讲河南话的博主",
         prompt_text="俺跟恁说，这胡辣汤啊，得配上油馍头，一口下去，得劲得很！",
         text="中不中？中！今儿个晌午咱去喝胡辣汤，喝完再整俩水煎包，美得很！"),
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
    # 已经有的参考不重做：设计每次音色都不一样，重做了前面的结果就对不上了
    for voice in [voice for voice in DESIGN + SHORT + MEME if not (OUT / f"{voice['key']}.wav").exists()]:
        pieces = [np.array(result.audio) for result in model.generate_voice_design(text=voice["prompt_text"], instruct=voice["instruct"], language="Chinese")]
        write(str(OUT / f"{voice['key']}.wav"), np.concatenate(pieces), model.sample_rate)
        print("design", voice["key"], flush=True)


def config():
    # 情绪和影视的参考文字来自数据集，要先跑过 emotion、drama 这两步（同一次运行里）
    def cases(voices, tag="Qwen3-TTS 声音设计"):
        return [dict(id=voice["key"], name=voice["name"], source=voice.get("source") or f"{tag}：{voice['instruct']}",
                     prompt=str((OUT / f"{voice['key']}.wav").relative_to(ROOT)), prompt_text=voice["prompt_text"], text=voice["text"]) for voice in voices]

    look = "每个声音读一句自己场景的台词：字说对、像参考声音、听着符合场景"
    conf = dict(groups=[dict(key="scene", name="配音场景", look=look, cases=cases(REAL + DESIGN + EMOTION + DRAMA)),
                        dict(key="short", name="短视频", look=look, cases=cases(SHORT, "Qwen3-TTS 声音设计（短视频）")),
                        dict(key="meme", name="搞笑角色", look=look, cases=cases(MEME, "Qwen3-TTS 声音设计（搞笑角色）"))])
    header = "# 配音场景：现成的基础人声（真人配音演员 + 声音设计）各读一句场景台词，由 scripts/research/tts/scene_voices.py 生成，别手改\n"
    (ROOT / "configs/tts/scene.yaml").write_text(header + yaml.safe_dump(conf, allow_unicode=True, sort_keys=False, width=1000))


if __name__ == "__main__":
    OUT.mkdir(parents=True, exist_ok=True)
    steps = sys.argv[1:] or ["real", "emotion", "drama", "config"]
    for step in steps:
        globals()[step]()
