// 「现场试」的预设：参考录音、要读的句子、模型。页面和 Vite 插件（showcase/server/tts-lab.ts）共用

// line：配音场景的声音（configs/tts/scene.yaml，scripts/research/tts/scene_voices.py 生成）配一句自己场景的台词，选中时自动填进「要读的话」
export type RefPreset = { key: string; name: string; note: string; path: string; text: string; line?: string }
export type TextPreset = { key: string; name: string; text: string }
export type LabModel = { key: string; name: string; note: string }

export const refPresets: RefPreset[] = [
  { key: 'tobe', name: '你的声音', note: '13.5 秒，自动转写的文字稿', path: 'data/input/voice-cloning/refs/user/tobe-voice.wav', text: '这是一段声音克隆测试的样本，用来测试AI语音转录的一个效果。' },
  {
    key: 'female',
    name: '女声（录音棚）',
    note: 'AISHELL-3 SSB0005，10 秒',
    path: 'data/input/tts-eval/ref-length/SSB0005/ref10s.wav',
    text: '经广州日报报道后成为了社会热点，反倒会伤害国家队的长远利益。',
  },
  {
    key: 'male',
    name: '男声（录音棚）',
    note: 'AISHELL-3 SSB0273，10 秒',
    path: 'data/input/tts-eval/ref-length/SSB0273/ref10s.wav',
    text: '在她面前是一个诡异的镜子，相关公司股票走势中国人寿中国平安新华保险。',
  },
  {
    key: 'noisy',
    name: '真实环境（有底噪）',
    note: 'CV3-Eval，8.3 秒',
    path: 'data/input/tts-eval/cv3-eval/wavs/cv3-wild/zero_shot_uttid_407.wav',
    text: '希望大多数人都能意识到，从长远来看，与他人合作才是最佳选择。',
  },
  {
    key: 'happy',
    name: '开心的语气',
    note: 'CV3-Eval 情绪参考，4.8 秒',
    path: 'data/input/tts-eval/cv3-eval/wavs/cv3-emotion/emotion_zeroshot_happy_high_uttid_12.wav',
    text: '今天好饱,也挺开心的,睡觉喽,乌拉拉乌拉拉,晚安。',
  },
  {
    key: 'news',
    name: '新闻主播',
    note: 'MSceneSpeech 新闻稿四·出雲',
    path: 'data/input/tts-eval/scene/refs/news.wav',
    text: '遗留下的老厂房注入文化产业的新鲜血液，二十九处工业遗产变身工业展览馆、文化创业产业园等，',
    line: '本台消息，今年前三季度，全国新能源汽车产量同比增长百分之三十二，出口量再创历史新高。',
  },
  {
    key: 'narrator',
    name: '有声书旁白',
    note: 'MSceneSpeech 故事讲述文本四·旁白',
    path: 'data/input/tts-eval/scene/refs/narrator.wav',
    text: '老师问。知道农科所的老黄吗？学生们说知道，知道，有名的玉米育种专家。',
    line: '那天傍晚，雨下得很大。她撑着伞站在车站门口，看着一辆又一辆公交车开过去，却始终没有等到那个人。',
  },
  {
    key: 'storyteller',
    name: '讲故事大叔',
    note: 'MSceneSpeech 故事讲述文本二·拨云观星',
    path: 'data/input/tts-eval/scene/refs/storyteller.wav',
    text: '日本三越百货商店开张时，生怕不能引起人们的注意，于是他们特意雇了二十名美女，让她们穿艳光四射的古代和服，',
    line: '很久很久以前，在一座大山的深处，住着一位会讲故事的老木匠。每到月圆的晚上，村里的孩子们都会跑来听他讲故事。',
  },
  {
    key: 'host',
    name: '直播带货',
    note: 'MSceneSpeech 聊天对话二·运动男孩',
    path: 'data/input/tts-eval/scene/refs/host.wav',
    text: '恩。如果我们没收到货，那么点击申诉，当天钱就可以返回我们的账户里，',
    line: '家人们看过来，这款保温杯今天直播间只要三十九块九，买一送一，库存不多，喜欢的赶紧下单！',
  },
  {
    key: 'service',
    name: '客服',
    note: 'MSceneSpeech 客服问答三·温婉',
    path: 'data/input/tts-eval/scene/refs/service.wav',
    text: '如我想找个保洁的，不知道在哪找，或者想把自己的二手东西去置换，因为我看我们这边分类信息的网站做的也不行，',
    line: '您好，很高兴为您服务。您的订单已经发货了，预计明天下午送达，请您保持电话畅通。',
  },
  {
    key: 'manga',
    name: '漫画解说',
    note: 'Qwen3-TTS 声音设计',
    path: 'data/input/tts-eval/scene/refs/manga.wav',
    text: '大家好，今天给大家解说一部超燃的国漫。故事的主角，是一个被所有人看不起的少年。',
    line: '这个少年天生废柴，被全宗门嘲笑了整整三年。可谁也没想到，就在宗门大比那天，他一拳打碎了测试石碑，全场瞬间安静了。',
  },
  {
    key: 'trailer',
    name: '预告片',
    note: 'Qwen3-TTS 声音设计',
    path: 'data/input/tts-eval/scene/refs/trailer.wav',
    text: '在这个世界上，有些故事注定要被铭记，有些人注定要成为传奇。',
    line: '这个夏天，一场跨越千年的约定即将揭晓。七月十五日，全国影院，敬请期待。',
  },
  {
    key: 'girl',
    name: '元气少女',
    note: 'Qwen3-TTS 声音设计',
    path: 'data/input/tts-eval/scene/refs/girl.wav',
    text: '早上好呀！今天天气超级好，我们一起去公园玩吧，我还带了好多好吃的哦！',
    line: '哇，今天的蛋糕也太好看了吧！我能先拍张照片再吃吗？就一张，真的就一张！',
  },
  {
    key: 'boy',
    name: '热血少年',
    note: 'Qwen3-TTS 声音设计',
    path: 'data/input/tts-eval/scene/refs/boy.wav',
    text: '我一定会变得更强的！总有一天，我要让所有人都知道我的名字！',
    line: '我才不会放弃！就算倒下一百次，我也要站起来一百零一次！这一次，我一定要赢！',
  },
  {
    key: 'villain',
    name: '反派大叔',
    note: 'Qwen3-TTS 声音设计',
    path: 'data/input/tts-eval/scene/refs/villain.wav',
    text: '年轻人，你很有勇气。可惜啊，勇气这种东西，在我面前一文不值。',
    line: '呵呵，你以为你逃得掉吗？这座城里的每一条路，都在我的掌控之中。',
  },
  {
    key: 'grandma',
    name: '慈祥奶奶',
    note: 'Qwen3-TTS 声音设计',
    path: 'data/input/tts-eval/scene/refs/grandma.wav',
    text: '乖孙子，快过来坐，奶奶给你煮了你最爱吃的饺子，趁热吃啊。',
    line: '孩子啊，做事情不要急，一步一步来，慢慢就都好了。',
  },
]

export const textPresets: TextPreset[] = [
  { key: 'plain', name: '普通句子', text: '今天下午三点在三楼会议室开会，记得带上电脑和上周的数据。' },
  { key: 'polyphone', name: '多音字', text: '银行行长说，这批行李要重新称重，长期来看，还得调整一下发货的重量。' },
  { key: 'numbers', name: '数字金额', text: '会议定在2026年11月18日下午3点半，预算12500元，比去年增长了7.5%。' },
  { key: 'mixed', name: '中英夹杂', text: '我们用 Python 写了一个 API，部署到 GitHub 以后，延迟从 200ms 降到了 80ms。' },
  { key: 'tone', name: '问句感叹', text: '真的吗？你已经做完了？太好了！那我们明天就可以上线了。' },
  {
    key: 'long',
    name: '长段落',
    text: '我先同步一下这周的进度。登录页面的改版基本做完了，设计稿是上周三定的，这周一到周三在写代码，现在已经提测了。测试那边反馈了十二个问题，其中四个比较严重，主要是在 Safari 上样式会错位，还有一个是验证码收不到。这几个问题我打算明天上午全部改完。',
  },
]

export const labModels: LabModel[] = [
  { key: 'qwen3', name: 'Qwen3-TTS 1.7B', note: '默认，读得最准、最快' },
  { key: 'voxcpm2', name: 'VoxCPM2', note: '最像，慢一些' },
  { key: 'omnivoice', name: 'OmniVoice', note: '最省内存，参考别超过 20 秒' },
]
