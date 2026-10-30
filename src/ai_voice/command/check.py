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


class Inspector:
    def __init__(self, scope):
        self.selected = MODELS if scope == 'all' else [scope]
        self.scope = scope
        self.checks = []

    def add(self, identity, ok, code, message, required_for, **extra):
        if not set(required_for).intersection(self.selected):
            return
        self.checks.append(dict(id=identity, status='ok' if ok else 'error',
            code='OK' if ok else code, message=message, required_for=required_for, **extra))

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
                     ('' if valid else '，需要 3.11+'), required, path=executable)
            for name, models in wanted.items():
                item = data['modules'][name]
                self.add(f'{identity}.{name}', item['found'], 'DEPENDENCY_MISSING',
                    f'{name} 模块可发现（未导入验证）' if item['found'] else f'缺少或无法定位模块 {name}，请自行准备',
                    models, path=executable, details=item)
        except (OSError, ValueError, KeyError, subprocess.TimeoutExpired) as error:
            self.add(identity, False, 'PYTHON_UNAVAILABLE', f'Python 环境不可用：{error}', required, path=executable)
            for name, models in wanted.items():
                self.add(f'{identity}.{name}', False, 'DEPENDENCY_UNCHECKED',
                         f'环境不可用，无法检查 {name}', models, path=executable)

    def files(self, identity, folder, names, required):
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
            required, path=str(folder), details=dict(required_files=names, missing_files=missing))

    def run(self):
        try:
            settings = config()
            main = settings['python']
            mlx = settings['mlx_python']
            ffmpeg = settings['ffmpeg']
        except (ImportError, KeyError) as error:
            self.add('build', False, 'BUILD_CONFIG_MISSING', f'构建配置不可用，请重新构建：{error}', MODELS)
            return self.report()
        self.add('platform', platform.system() == 'Darwin', 'PLATFORM_UNSUPPORTED',
                 f'当前 {platform.system()}，此命令面向 macOS', MODELS)
        self.add('architecture', platform.machine() == 'arm64', 'ARCH_UNSUPPORTED',
                 f'当前 {platform.machine()}，Qwen MLX 需要 Apple Silicon', ['qwen'])
        shared = dict(funasr=MODELS, torch=MODELS, soundfile=MODELS, modelscope=MODELS)
        shared.update(sherpa_onnx=['sherpa'], huggingface_hub=['sherpa'], opencc=['nano', 'sherpa'])
        self.environment('python.main', main, shared)
        self.environment('python.mlx', mlx, {name: ['qwen'] for name in
            ['mlx', 'mlx_audio', 'soundfile', 'opencc', 'transformers', 'huggingface_hub']})
        try:
            result = subprocess.run([ffmpeg, '-version'], capture_output=True, text=True, timeout=5)
            valid = result.returncode == 0
            message = result.stdout.splitlines()[0] if valid and result.stdout else result.stderr[-1000:]
            self.add('ffmpeg', valid, 'FFMPEG_UNAVAILABLE', message or 'FFmpeg 无法执行', MODELS, path=ffmpeg)
        except (OSError, subprocess.TimeoutExpired) as error:
            self.add('ffmpeg', False, 'FFMPEG_UNAVAILABLE', f'FFmpeg 不可用：{error}', MODELS, path=ffmpeg)
        home = Path.home()
        hub = home / '.cache/huggingface/hub'
        ms = home / '.cache/modelscope/hub/models'
        self.files('model.vad', ms / 'iic/speech_fsmn_vad_zh-cn-16k-common-pytorch',
                   ['model.pt', 'config.yaml', 'configuration.json', 'am.mvn'], MODELS)
        self.files('model.qwen', hub / 'models--mlx-community--Qwen3-ASR-0.6B-8bit/snapshots/89e96d92ba34aca20b3e29fb10cc284097d1219f',
                   ['model.safetensors', 'config.json', 'vocab.json', 'merges.txt', 'preprocessor_config.json', 'tokenizer_config.json'], ['qwen'])
        self.files('model.nano', ms / 'FunAudioLLM/Fun-ASR-Nano-2512',
                   ['model.pt', 'configuration.json', 'config.yaml', 'multilingual.tiktoken'] +
                   [f'Qwen3-0.6B/{name}' for name in ['tokenizer.json', 'config.json', 'tokenizer_config.json',
                    'generation_config.json', 'merges.txt', 'vocab.json']], ['nano'])
        self.files('model.sherpa', hub / 'models--csukuangfj--sherpa-onnx-sense-voice-zh-en-ja-ko-yue-2024-07-17/snapshots/2365baeacb507f821a0c8120fcee3d484dba7a07',
                   ['model.int8.onnx', 'tokens.txt', 'LICENSE'], ['sherpa'])
        for name, target in zip(['root', 'run', 'tmp'], paths()):
            ancestor = target
            while not ancestor.exists() and ancestor != ancestor.parent:
                ancestor = ancestor.parent
            valid = not target.is_symlink() and ancestor.is_dir() and os.access(ancestor, os.W_OK | os.X_OK)
            self.add(f'cache.{name}', valid, 'CACHE_UNAVAILABLE',
                     '目录可访问或父目录允许创建（未试写）' if valid else '目录不可用、无权限或是软链接',
                     MODELS, path=str(target))
        return self.report()

    def report(self):
        ok = all(item['status'] == 'ok' for item in self.checks)
        failed = sum(item['status'] != 'ok' for item in self.checks)
        return dict(schema_version=1, scope=self.scope, level='static', ok=ok,
                    message='静态检查通过；未验证模型加载或推理' if ok else f'{failed} 项检查未通过，请自行准备所需环境或文件',
                    checks=self.checks)


def inspect(scope='all'):
    return Inspector(scope).run()
