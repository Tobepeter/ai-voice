# snd 用法

`snd make "英文描述" -o x.wav` 做音效，`snd describe x.wav` 听它像什么，`snd match x.wav "英文描述"` 判断对不对题。命令和参数与 earshot 一样，提示里的 earshot 命令都已换成 snd

## 先记住四条

- 先选来源再动手：snd 偏写实，适合环境声和常见动作；界面音、抽象的提示音用代码合成往往更合适，动物和具体少见的声音直接找录音，见 `source`
- 描述只写英文。中文会被随便配一个还不报错，所以 snd 直接拒绝（退出码 2），自己先翻译
- 库里没有的东西，它经常拿相近的凑数且不说。交付前用 `snd match 文件 "原描述"` 听一遍，具体的实物声不是 strong 或 plausible 就当没做出来；界面音、抽象音、长循环分低不算错，别因此扔掉
- 它判断不了好不好听、风格合不合。同类候选之间只能粗筛，最后一轮留给人听

## 按要做的事找

| 要做 | 命令 | 细节 |
|---|---|---|
| 定用哪种来源、去哪找录音 | — | `source` |
| 做一个音效 | `snd make "..." -o x.wav` | `make` |
| 做一组（界面、游戏、动效） | `snd make --set ui -o 目录` 或 `--spec 清单.json` | `make` |
| 库里没有的 | `snd build "..." --part "..." -o x.wav` | `make` |
| 听一个文件像什么 | `snd describe x.wav` | `listen` |
| 对不对题 | `snd match x.wav "..."` | `listen` |
| 长录音里找某一段 | `snd find long.wav "..."` | `listen` |
| 一堆候选里挑 | `snd rank "..." a.wav b.wav …` | `pick` |
| 时长、响度、削波、几声 | `snd measure x.wav --json` | `listen` |

## 后台

- 第一次调用自动拉起后台：做音效等几秒，第一次听要加载模型，等 10–30 秒；之后都是零点几秒
- 同时发多个命令会排队，最多等 2 分钟，不用自己串行；加 `--no-wait` 就不排队，繁忙时退出码 3
- 空闲 10 分钟自动退出；要连续干活先 `snd warmup`，长时间用就 `snd warmup --idle-timeout 1800`
- 出问题先跑 `snd doctor`，照 → 后面的命令处理；`snd status` 看后台，`snd logs` 看日志
- 输出：`-o` 写音频，`--json` 打印完整结果，`--out 文件` 把结果 JSON 写进文件。wav 最稳；本机 ffmpeg 没有 libvorbis，写不了 .ogg，要压缩就用 `--format opus` 或 mp3
