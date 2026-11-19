// 「现场试」的预设：参考录音、要读的句子、模型。页面和 Vite 插件（showcase/server/tts-lab.ts）共用

export type RefPreset = { key: string; name: string; note: string; path: string; text: string }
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
