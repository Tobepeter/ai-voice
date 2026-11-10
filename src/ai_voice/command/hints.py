"""环境缺东西时的修复命令，stt check 和构建脚本共用；构建脚本用系统 Python 跑，这里只能依赖标准库，语法也要兼容 3.9"""

BUILD = 'python3 scripts/build-stt.py'
ENV_SETUP = {
    'python.main': 'uv sync --locked --extra benchmark --extra materials',
    'python.mlx': 'uv venv --clear --python 3.11 .temp/playground/mlx-stt/.venv && '
                  'uv pip install --python .temp/playground/mlx-stt/.venv/bin/python -r configs/stt-ui-requirements.txt',
}
PACKAGES = dict(opencc='opencc-python-reimplemented')


def at_root(command):
    return f'在项目根目录运行：{command}'


def install(identity, executable, module):
    """主环境只补缺的包：它和 uv.lock 可能有漂移，uv sync 会卸掉别的包"""
    if identity != 'python.main':
        return at_root(ENV_SETUP[identity])
    return f"uv pip install --python {executable} {PACKAGES.get(module, module.replace('_', '-'))}"
