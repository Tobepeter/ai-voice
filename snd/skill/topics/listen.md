# 听声音

describe、match、find、realness、measure 各能回答什么，可信到什么程度

| 命令 | 回答什么 | 实测可信度 |
|---|---|---|
| `describe x.wav` | 最像的几个描述和 AudioSet 标签，加测量值 | z ≥ 3 算清楚，2.5–3 是可能 |
| `match x.wav "…"` | strong / plausible / weak / no match | 真对题的 97% 判对；同类易混的（狗和狼、雨和流水）40% 也判对；不相干的 3.5% |
| `find long.wav "…" --top 3` | 长录音里最像的几段时间 | 第一个就对 75% |
| `realness x.wav` | 真录音还是代码合成 | 真录音 100% 判真；但 snd 自己做的 94% 也判真，别拿它验 make 的结果 |
| `measure x.wav --json` | 时长、峰值、LUFS、削波（`clipped_samples`）、几声（`onset_count`）等 | 纯计算，不用模型 |

- 都不管好不好听，也不管吵不吵、合不合风格
- match 只对具体的实物声有参考价值：33 个手写合成音只有 2 个判 strong，用户却更喜欢其中不少；长循环的分也常偏低
- 判 strong 也要看后面「It sounds most like」的第一名：不是一类、z 还明显更高，就当可疑（拼的知了 3.0，蜜蜂飞过 4.4）；z 比描述低就不用管（真鸭子 5.4，军鼓 3.0）
- 区分不了「一声」和「几声」，要靠 measure 的 `onset_count`
- 片段用 `--start 秒 --end 秒`
