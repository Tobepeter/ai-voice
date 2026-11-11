"""只读静态预检；不加载模型，不启动后台"""
from __future__ import annotations

import json
import os
import platform
import subprocess
import sys
from pathlib import Path

from .hints import BUILD, ENV_SETUP, at_root, install
from .runtime import Failure, bundled, config, paths
from .runtime import models as build_models
from .runtime import find_ffmpeg

MODELS = ['qwen', 'nano', 'sherpa']
# 和 ai_voice.vad 里的一致；这里不导入它，免得 check 把 numpy 带进来
VAD_FILES = ['model_quant.onnx', 'config.yaml', 'am.mvn']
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


def tool(executable, name, fallback):
    """开发版的环境里装了下载工具就用它；独立版或环境里没有时，借 uvx 临时跑"""
    path = Path(executable).with_name(name) if executable else None
    return str(path) if path and path.is_file() else fallback


def huggingface(executable, repository, revision):
    return f"{tool(executable, 'hf', 'uvx --from huggingface_hub hf')} download {repository} --revision {revision}"


def modelscope(executable, repository):
    return f"{tool(executable, 'modelscope', 'uvx modelscope')} download --model {repository}"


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
            included = build_models()
            workers = {} if bundled() else settings['workers']
        except (ImportError, KeyError) as error:
            self.add('build', False, 'BUILD_CONFIG_MISSING', f'构建配置不可用，请重新构建：{error}', MODELS, hint=at_root(BUILD))
            return self.report()
        if self.scope == 'all':
            # 默认只查这个构建带了的模型；明确用 --model 查一个没带的才报错
            self.selected = list(included)
        for name in self.selected:
            if name not in included:
                self.add(f'build.{name}', False, 'MODEL_NOT_IN_BUILD', f'这个构建没有包含 {name}，只有 {"、".join(included)}', [name],
                         hint=f'用开发版构建并加上它：{at_root(BUILD)} --dev --models {",".join([*included, name])}')
        self.selected = [name for name in self.selected if name in included]
        self.add('platform', platform.system() == 'Darwin', 'PLATFORM_UNSUPPORTED',
                 f'当前 {platform.system()}，此命令面向 macOS', MODELS, hint='目前只支持 macOS，没有其他系统的版本')
        self.add('architecture', platform.machine() == 'arm64', 'ARCH_UNSUPPORTED',
                 f'当前 {platform.machine()}，Qwen MLX 需要 Apple Silicon', ['qwen'],
                 hint='Qwen 只能在 Apple Silicon 上跑，Intel Mac 改用 --model nano 或 --model sherpa')
        if bundled():
            # 独立版的解释器和依赖都在包里，PyInstaller 打包时已经收齐，这里不再逐个查模块
            self.add('runtime', True, 'OK', '独立版，自带 Python 和依赖', MODELS, path=sys.executable)
        else:
            vad = dict(soundfile=MODELS, onnxruntime=MODELS, kaldi_native_fbank=MODELS, yaml=MODELS)
            self.environment('python.mlx', workers.get('qwen', settings['python']), {**{name: ['qwen'] for name in
                ['mlx', 'mlx_audio', 'opencc', 'transformers', 'huggingface_hub']}, **{name: ['qwen'] for name in vad}})
            if set(['nano', 'sherpa']).intersection(self.selected):
                self.environment('python.main', workers.get('nano') or workers.get('sherpa'), dict(
                    {name: ['nano', 'sherpa'] for name in vad}, funasr=['nano'], torch=['nano'], modelscope=['nano'],
                    sherpa_onnx=['sherpa'], huggingface_hub=['sherpa'], opencc=['nano', 'sherpa']))
        ffmpeg_hint = 'brew install ffmpeg'
        try:
            ffmpeg = find_ffmpeg(settings.get('ffmpeg'))
            result = subprocess.run([ffmpeg, '-version'], capture_output=True, text=True, timeout=5)
            valid = result.returncode == 0
            message = result.stdout.splitlines()[0] if valid and result.stdout else result.stderr[-1000:]
            self.add('ffmpeg', valid, 'FFMPEG_UNAVAILABLE', message or 'FFmpeg 无法执行', MODELS, hint=ffmpeg_hint, path=ffmpeg)
        except (OSError, subprocess.TimeoutExpired, Failure) as error:
            self.add('ffmpeg', False, 'FFMPEG_UNAVAILABLE', f'FFmpeg 不可用：{error}', MODELS, hint=ffmpeg_hint)
        home = Path.home()
        hub = home / '.cache/huggingface/hub'
        ms = home / '.cache/modelscope/hub/models'
        qwen, sherpa = '89e96d92ba34aca20b3e29fb10cc284097d1219f', '2365baeacb507f821a0c8120fcee3d484dba7a07'
        sherpa_repository = 'csukuangfj/sherpa-onnx-sense-voice-zh-en-ja-ko-yue-2024-07-17'
        mlx, main = workers.get('qwen'), workers.get('nano') or workers.get('sherpa')
        self.files('model.vad', ms / 'iic/speech_fsmn_vad_zh-cn-16k-common-onnx', VAD_FILES, MODELS,
                   hint=modelscope(main or mlx, 'iic/speech_fsmn_vad_zh-cn-16k-common-onnx'))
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
