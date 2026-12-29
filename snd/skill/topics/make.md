# 做音效

怎么写描述、怎么读回答、做一组、库里没有时怎么办

## 写描述

- 先写东西或动作，再写形容：`a wooden drawer closing`、`footsteps on gravel`、`coin pickup, 8-bit`
- 场合放后面，用 when 引出：`a soft low thump when the card settles`；产品名、地点不起作用
- `on` / `in` 后面是表面或地点：`rain on wood`
- 一下还是一串：`a single knock` 是一下，`three knocks` 是一串；`--events N` 可以强制
- 想换感觉就换形容词重做（softer、darker、bigger、longer），不用先翻目录
- 环境声只写声音本身，别带地点、季节、远近：`distant birds chirping outside a window` 被做成了窗外风声
- 选错了就用 `snd sounds --search bird` 查库，再用 `--sound forest/morning` 指定
- 游戏里反复出现的声音要几个版本：`--n 8`

## 读回答

第一行最重要：`x.wav: door/knock (0.86 s, peak at 0.54 s, -17 LUFS, clean) [door knock]`，依次是选中的设计、时长、最响的位置、响度、质检。不是 `clean` 就换 `--seed` 重做

| 出现这行 | 意思 | 怎么办 |
|---|---|---|
| `also: a, b, c` | 备选 | 不合适就 `--sound 备选ID` |
| `also (the pick is a guess: …)` | 选中的是猜的 | 按备选的说明挑一个，或换个说法 |
| `earshot makes no X; ID is only the nearest` | 库里没有，文件是替身 | 走下面「库里没有」 |
| `not understood: 词` | 这些词没起作用 | 要紧的话换个说法 |
| `not in this sound: 词` | 请求里另一样东西没做进去 | 单独再做一个 |

实测：常见英文请求 26 个里 25 个对题；库里没有的 4 个（调制解调器、婴儿哭、小提琴、鸽子）都没出现「makes no」这行，鸽子被做成了猫头鹰。所以「没报替身」不等于做对了，交付前要 `snd match`

## 做一组

一次调用做完，响度会统一，不要循环调 make

- 现成的套：`snd make --set ui -o sounds`，`ui` 17 个、`game` 22 个、`arcade` 16 个（8-bit）、`film` 17 个（动效）
- 自己列：`{"sounds": [{"name": "tap", "want": "a soft tap"}, …]}` 写进 JSON，`snd make --spec list.json -o sounds`；加 `"set": "ui"` 就是在套装上增改

## 库里没有

1. `snd sounds --search 词` 查库里有没有相近的
2. `snd build "描述" --part "部件1" --part "部件2" -o x.wav`，用录音部件拼，读回答里的 `fit:` 和 `still off:`；再用 match 听一遍，判 strong 也可能是错的，怎么看见 `listen`
3. 拼一次不像就别再试，按 `source` 主题找录音，并告诉用户库里没有
