"""只读静态预检；不加载模型，不启动后台"""
from __future__ import annotations

import json
import os
import platform
import subprocess
import sys
from pathlib import Path

from ai_voice import catalog

from .hints import BUILD, ENV_SETUP, at_root, install
from .runtime import Failure, bundled, config, paths
from .runtime import models as build_models
from .runtime import find_ffmpeg

MODELS = ['qwen', 'nano', 'sherpa']
DEFAULT = catalog.DEFAULT
# 给界面分类用，按 id 的前缀定
KINDS = dict(platform='platform', architecture='platform', runtime='dependency', python='dependency',
             ffmpeg='ffmpeg', model='model', cache='cache', build='build')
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


def download(executable, source, names):
    """下载缺的那几个文件；用了缓存环境变量时带上，免得复制到别的终端下到默认位置"""
    if source['hub'] == 'huggingface':
        command = f"{tool(executable, 'hf', 'uvx --from huggingface_hub hf')} download {source['repo_id']} {' '.join(names)} --revision {source['revision']}"
    else:
        command = f"{tool(executable, 'modelscope', 'uvx modelscope')} download --model {source['repo_id']} {' '.join(names)}"
    env = catalog.caches()[source['hub']]['env']
    return f"{env}={os.environ[env]} {command}" if env else command


class Inspector:
    def __init__(self, scope):
        self.selected = MODELS if scope == 'all' else [scope]
        self.scope = scope
        self.checks = []

    def add(self, identity, ok, code, message, required_for, hint=None, **extra):
        if not set(required_for).intersection(self.selected):
            return
        item = dict(id=identity, kind=KINDS[identity.split('.')[0]], status='ok' if ok else 'error',
            code='OK' if ok else code, message=message, required_for=required_for,
            required_for_default=DEFAULT in required_for, **extra)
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

    def model(self, key, required, executable):
        """模型文件在不在、去哪下；目录跟着 HF_HOME / MODELSCOPE_CACHE 走，和运行时取的是同一个"""
        if not set(required).intersection(self.selected):
            return
        source, folder, missing = catalog.locate(key)
        files = catalog.FILES[key]
        sizes = {name: size for name, size, _ in files}
        sources = [dict(hub=item['hub'], repo_id=item['repo_id'], revision=item['revision'],
                        path=str(catalog.source_path(item)), base_url=catalog.file_url(item, ''))
                   for item in catalog.MODELS[key]['sources']]
        info = dict(key=key, name=catalog.MODELS[key]['name'], hub=source['hub'], repo_id=source['repo_id'],
                    revision=source['revision'], expected_path=str(folder),
                    size_bytes=sum(sizes.values()), missing_bytes=sum(sizes[name] for name in missing),
                    files=[dict(name=name, size_bytes=size, sha256=digest, present=name not in missing)
                           for name, size, digest in files],
                    missing_files=missing, sources=sources)
        self.add(f'model.{key}', not missing, 'MODEL_FILES_MISSING',
            '必要文件齐全、大小对得上（未校验哈希或加载）' if not missing else
            f'缺 {len(missing)} 个模型文件，约 {info["missing_bytes"] / 1e6:.0f} MB，放到 expected_path 下即可',
            required, hint=download(executable, source, missing), path=str(folder), model=info)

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
        # 独立版自带 FFmpeg，找不到说明包不完整
        ffmpeg_hint = '独立版自带的 FFmpeg 不见了，重新安装这份 stt' if bundled() else 'brew install ffmpeg'
        try:
            ffmpeg = find_ffmpeg(settings.get('ffmpeg'))
            result = subprocess.run([ffmpeg, '-version'], capture_output=True, text=True, timeout=5)
            valid = result.returncode == 0
            message = result.stdout.splitlines()[0] if valid and result.stdout else result.stderr[-1000:]
            self.add('ffmpeg', valid, 'FFMPEG_UNAVAILABLE', message or 'FFmpeg 无法执行', MODELS, hint=ffmpeg_hint, path=ffmpeg)
        except (OSError, subprocess.TimeoutExpired, Failure) as error:
            self.add('ffmpeg', False, 'FFMPEG_UNAVAILABLE', f'FFmpeg 不可用：{error}', MODELS, hint=ffmpeg_hint)
        mlx, main = workers.get('qwen'), workers.get('nano') or workers.get('sherpa')
        self.model('vad', MODELS, main or mlx)
        self.model('qwen', ['qwen'], mlx)
        self.model('nano', ['nano'], main)
        self.model('sherpa', ['sherpa'], main)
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
        failed = [item for item in self.checks if item['status'] != 'ok']
        ready = [name for name in self.selected if name in MODELS and
                 all(item['status'] == 'ok' for item in self.checks if name in item['required_for'])]
        missing = []
        for item in failed:
            entry = dict(id=item['id'], kind=item['kind'], code=item['code'], required_for=item['required_for'],
                         required_for_default=item['required_for_default'], hint=item.get('hint'))
            if 'model' in item:
                model = item['model']
                entry.update(model=model['key'], size_bytes=model['missing_bytes'], expected_path=model['expected_path'],
                             files=model['missing_files'], repo_id=model['repo_id'], hub=model['hub'])
            missing.append(entry)
        return dict(schema_version=2, scope=self.scope, level='static', ok=ok,
                    message='静态检查通过；未验证模型加载或推理' if ok else f'{len(failed)} 项检查未通过，修复办法见各项的 hint',
                    default_model=DEFAULT, ready_models=ready, missing=missing,
                    download_bytes=sum(entry.get('size_bytes', 0) for entry in missing),
                    caches=catalog.caches(), checks=self.checks)


def inspect(scope='all'):
    return Inspector(scope).run()
