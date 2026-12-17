# snd

earshot 的常驻包装：用英文描述做音效、听声音文件。模型在后台只加载一次，之后每次调用零点几秒，给 agent 用；给 agent 的用法见 `snd skill show`

## 安装

```bash
python3 snd/install.py --index https://pypi.tuna.tsinghua.edu.cn/simple
snd doctor
snd skill install
```

- 环境在 `snd/.venv`（约 1.2 GB，大头是 torch），`~/.local/bin/snd` 软链到 `bin/snd`，跑的是工作区源码，改代码不用重装
- earshot 从源码装（PyPI 上同名的是另一个项目），默认 `work/git-proj/earshot`，版本锁在 `earshot.lock`
- 两个听声音的模型（CLAP 740 MB、AST 330 MB）从全局 Hugging Face 缓存读；缺了 `snd doctor --fetch` 下载，默认不联网

## 后台

| 项 | 做法 |
|---|---|
| 通信 | Unix Socket `~/Library/Caches/snd/run/daemon.sock`，日志在同一目录；只做 CLI，不开 HTTP |
| 命令 | snd 自己的管理命令之外，全部原样交给 earshot 的 `cli.main`，输出边跑边传回；提示里的 `earshot 命令` 换成 `snd` |
| 拉起 | 第一次调用自动拉起，文件锁防止同时拉起多个；起不来就在当前进程里跑，`SND_NO_DAEMON=1` 也是 |
| 并发 | 一次跑一个；其他请求排队，最多等 120 秒；`--no-wait` 或前面是 build / forge 这类长任务时直接返回繁忙（退出码 3） |
| 释放 | 空闲 600 秒整个进程退出；`snd warmup --idle-timeout 秒数`，`-1` 不退；`snd stop` 立刻停 |
| 预热 | `snd warmup` 全部（约 2 GB），`--only make`（约 0.3–1 GB）或 `--only listen` |
| 版本 | 构建号 = snd 源码修改时间 + earshot 提交号；客户端发现和后台不一致，等后台做完手上的任务自动换新 |
| 中文 | make / build / match / rank / find 的描述里有中文就拒绝（退出码 2），文件路径不算 |
| 清理 | earshot 会把听过的音频解码存进 `~/.cache/earshot/decoded` 且从不删；snd 每天最多清一次：7 天没用过的删掉，总量超过 2 GB 从最久没用的删起；`snd clean` 手动清。APFS 读文件不更新访问时间，所以 snd 每次命中缓存时自己更新文件时间 |

## 升级 earshot

拿到新版源码（git clone，或按文件下载的快照，目录里放 `.upstream-sha`）后：

```bash
python3 snd/install.py upgrade <新源码目录>
```

装进环境、跑冒烟题（做一个音效、听一次），都过了才改 `earshot.lock`；依赖有变时对照新版 `pyproject.toml` 改 `requirements.txt`

## 测试

```bash
cd snd && .venv/bin/python -m unittest tests.test_snd
```

## 实测（M4，2026-12-18）

- 后台起来后：做音效 0.2 秒，match 0.1 秒；第一次 describe 要加载模型约 30 秒
- 新环境第一次做音效约 55 秒（numba 编译，只发生一次）
- 并发 7 个 describe 排队全部成功，共 10 秒；4 个调用同时拉起只起一个后台
- 常驻内存：只做音效约 0.3 GB，加载两个模型后约 1.4–2 GB
