"""只读静态预检；不加载模型，不启动后台"""
from __future__ import annotations

import json
import os
import platform
import subprocess
from pathlib import Path

from .runtime import config, paths

MODELS = ['qwen', 'nano', 'sherpa']
PROBE = '''
import importlib.util,json,sys
modules=json.loads(sys.argv[1])
checks={}
for name in modules:
    try:
        checks[name]=dict(found=importlib.util.find_spec(name) is not None)
    except Exception as error:
        checks[name]=dict(found=False,error=str(error))
print(json.dumps(dict(version=list(sys.version_info[:3]),modules=checks)))
'''
BUILD = 'python3 scripts/build-stt.py'
# 没通过时给的修复办法只是提示，stt 自己不安装、不下载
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


def tool(executable, name):
    return Path(executable).with_name(name)


def huggingface(executable, repository, revision):
    return f"{tool(executable, 'hf')} download {repository} --revision {revision}"


def modelscope(executable, repository):
    return f"{tool(executable, 'modelscope')} download --model {repository}"


class Inspector:
    def __init__(self, scope):
        self.selected = MODELS if scope == 'all' else [scope]
        self.scope = scope
        self.checks = []

    def add(self, identity, ok, code, message, required_for, hint=None, **extra):
        if not set(required_for).intersection(self.selected):
            return
        item = dict(id=identity, status='ok' if ok else 'error',
            code='OK' if ok else code, message=message, required_for=required_for, **extra)
        if hint and not ok:
            item['hint'] = hint
        self.checks.append(item)

    def environment(self, identity, executable, modules):
        required = sorted(set(model for models in modules.values() for model in models))
        if not set(required).intersection(self.selected):
            return
        wanted = {name: models for name, models in modules.items() if set(models).intersection(self.selected)}
        try:
            result = subprocess.run([executable, '-c', PROBE, json.dumps(list(wanted))],
                capture_output=True, text=True, timeout=5,
                env=dict(os.environ, PYTHONDONTWRITEBYTECODE='1'))
            if result.returncode:
                raise ValueError(result.stderr.strip()[-1000:] or f'退出码 {result.returncode}')
            data = json.loads(result.stdout)
            version = data['version']
            valid = version >= [3, 11]
            self.add(identity, valid, 'PYTHON_VERSION', f"Python {'.'.join(map(str, version))}" +
                     ('' if valid else '，需要 3.11+'), required, hint=at_root(ENV_SETUP[identity]), path=executable)
            for name, models in wanted.items():
                item = data['modules'][name]
                self.add(f'{identity}.{name}', item['found'], 'DEPENDENCY_MISSING',
                    f'{name} 模块可发现（未导入验证）' if item['found'] else f'缺少或无法定位模块 {name}，请自行准备',
                    models, hint=install(identity, executable, name), path=executable, details=item)
        except (OSError, ValueError, KeyError, subprocess.TimeoutExpired) as error:
            self.add(identity, False, 'PYTHON_UNAVAILABLE', f'Python 环境不可用：{error}', required,
                     hint=f'{at_root(ENV_SETUP[identity])}；如果工程移动过，改为重新运行 {BUILD}', path=executable)
            for name, models in wanted.items():
                self.add(f'{identity}.{name}', False, 'DEPENDENCY_UNCHECKED',
                         f'环境不可用，无法检查 {name}', models, hint='先解决这个 Python 环境的问题', path=executable)

    def files(self, identity, folder, names, required, hint=None):
        if not set(required).intersection(self.selected):
            return
        missing = []
        for name in names:
            path = folder / name
            try:
                valid = path.is_file() and path.stat().st_size > 0 and os.access(path, os.R_OK)
            except OSError:
                valid = False
            if not valid:
                missing.append(name)
        self.add(identity, not missing, 'MODEL_FILES_MISSING',
            '必要文件存在且可读（未校验哈希或加载）' if not missing else '缺少、空白或不可读的模型文件，请自行准备',
            required, hint=hint, path=str(folder), details=dict(required_files=names, missing_files=missing))

    def run(self):
        try:
            settings = config()
            main = settings['python']
            mlx = settings['mlx_python']
            ffmpeg = settings['ffmpeg']
        except (ImportError, KeyError) as error:
            self.add('build', False, 'BUILD_CONFIG_MISSING', f'构建配置不可用，请重新构建：{error}', MODELS, hint=at_root(BUILD))
            return self.report()
        self.add('platform', platform.system() == 'Darwin', 'PLATFORM_UNSUPPORTED',
                 f'当前 {platform.system()}，此命令面向 macOS', MODELS, hint='目前只支持 macOS，没有其他系统的版本')
        self.add('architecture', platform.machine() == 'arm64', 'ARCH_UNSUPPORTED',
                 f'当前 {platform.machine()}，Qwen MLX 需要 Apple Silicon', ['qwen'],
                 hint='Qwen 只能在 Apple Silicon 上跑，Intel Mac 改用 --model nano 或 --model sherpa')
        shared = dict(funasr=MODELS, torch=MODELS, soundfile=MODELS, modelscope=MODELS)
        shared.update(sherpa_onnx=['sherpa'], huggingface_hub=['sherpa'], opencc=['nano', 'sherpa'])
        self.environment('python.main', main, shared)
        self.environment('python.mlx', mlx, {name: ['qwen'] for name in
            ['mlx', 'mlx_audio', 'soundfile', 'opencc', 'transformers', 'huggingface_hub']})
        ffmpeg_hint = f'brew install ffmpeg；装到了别的路径就在项目根目录重新运行 {BUILD}'
        try:
            result = subprocess.run([ffmpeg, '-version'], capture_output=True, text=True, timeout=5)
            valid = result.returncode == 0
            message = result.stdout.splitlines()[0] if valid and result.stdout else result.stderr[-1000:]
            self.add('ffmpeg', valid, 'FFMPEG_UNAVAILABLE', message or 'FFmpeg 无法执行', MODELS, hint=ffmpeg_hint, path=ffmpeg)
        except (OSError, subprocess.TimeoutExpired) as error:
            self.add('ffmpeg', False, 'FFMPEG_UNAVAILABLE', f'FFmpeg 不可用：{error}', MODELS, hint=ffmpeg_hint, path=ffmpeg)
        home = Path.home()
        hub = home / '.cache/huggingface/hub'
        ms = home / '.cache/modelscope/hub/models'
        qwen, sherpa = '89e96d92ba34aca20b3e29fb10cc284097d1219f', '2365baeacb507f821a0c8120fcee3d484dba7a07'
        sherpa_repository = 'csukuangfj/sherpa-onnx-sense-voice-zh-en-ja-ko-yue-2024-07-17'
        self.files('model.vad', ms / 'iic/speech_fsmn_vad_zh-cn-16k-common-pytorch',
                   ['model.pt', 'config.yaml', 'configuration.json', 'am.mvn'], MODELS,
                   hint=modelscope(main, 'iic/speech_fsmn_vad_zh-cn-16k-common-pytorch'))
        self.files('model.qwen', hub / f'models--mlx-community--Qwen3-ASR-0.6B-8bit/snapshots/{qwen}',
                   ['model.safetensors', 'config.json', 'vocab.json', 'merges.txt', 'preprocessor_config.json', 'tokenizer_config.json'], ['qwen'],
                   hint=huggingface(mlx, 'mlx-community/Qwen3-ASR-0.6B-8bit', qwen))
        self.files('model.nano', ms / 'FunAudioLLM/Fun-ASR-Nano-2512',
                   ['model.pt', 'configuration.json', 'config.yaml', 'multilingual.tiktoken'] +
                   [f'Qwen3-0.6B/{name}' for name in ['tokenizer.json', 'config.json', 'tokenizer_config.json',
                    'generation_config.json', 'merges.txt', 'vocab.json']], ['nano'],
                   hint=modelscope(main, 'FunAudioLLM/Fun-ASR-Nano-2512'))
        self.files('model.sherpa', hub / f'models--csukuangfj--sherpa-onnx-sense-voice-zh-en-ja-ko-yue-2024-07-17/snapshots/{sherpa}',
                   ['model.int8.onnx', 'tokens.txt', 'LICENSE'], ['sherpa'],
                   hint=huggingface(main, sherpa_repository, sherpa))
        for name, target in zip(['root', 'run', 'tmp'], paths()):
            ancestor = target
            while not ancestor.exists() and ancestor != ancestor.parent:
                ancestor = ancestor.parent
            valid = not target.is_symlink() and ancestor.is_dir() and os.access(ancestor, os.W_OK | os.X_OK)
            self.add(f'cache.{name}', valid, 'CACHE_UNAVAILABLE',
                     '目录可访问或父目录允许创建（未试写）' if valid else '目录不可用、无权限或是软链接',
                     MODELS, hint=f'确认 {target} 不是软链接，并且你有写入权限', path=str(target))
        return self.report()

    def report(self):
        ok = all(item['status'] == 'ok' for item in self.checks)
        failed = sum(item['status'] != 'ok' for item in self.checks)
        return dict(schema_version=1, scope=self.scope, level='static', ok=ok,
                    message='静态检查通过；未验证模型加载或推理' if ok else f'{failed} 项检查未通过，请自行准备所需环境或文件，修复办法见各项的 hint',
                    checks=self.checks)


def inspect(scope='all'):
    return Inspector(scope).run()
