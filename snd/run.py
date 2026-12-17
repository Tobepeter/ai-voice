"""snd 的入口脚本：bin/snd 用 snd/.venv 的解释器跑它；脚本所在目录就是 sys.path[0]，能直接 import snd"""
import sys

from snd.client import main

sys.exit(main())
