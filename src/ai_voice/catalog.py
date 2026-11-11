"""stt 用到的模型：来源、版本、必要文件、大小和本机缓存位置

check、Qwen worker、VAD 都从这里取路径，用 HF_HOME / MODELSCOPE_CACHE 等环境变量改缓存位置时三处一致
只用标准库，check 导入它不会带进 numpy
"""
from __future__ import annotations

import os
from pathlib import Path

# 不传 --model 时用哪个；独立版只带它
DEFAULT = 'qwen'

# 文件名、字节数、sha256；本机能跑通的那份算出来的
FILES = {
    'qwen': [
        ('model.safetensors', 1006229426, 'b5bfe4abc1b4c6e58b633096682ec2b6297298add1527119936107d211adf0e8'),
        ('config.json', 7187, '5d104a945fed08728ab010f12bf3ce5ab4d0794bba276d81bff5bd83ae9d2be0'),
        ('vocab.json', 2776833, 'ca10d7e9fb3ed18575dd1e277a2579c16d108e32f27439684afa0e10b1440910'),
        ('merges.txt', 1671853, '8831e4f1a044471340f7c0a83d7bd71306a5b867e95fd870f74d0c5308a904d5'),
        ('preprocessor_config.json', 330, '45e120a4eda2c20c5d7f2ea9354e63536bf35e27aa573fb7cdf78017b378770d'),
        ('tokenizer_config.json', 12487, '4942d005604266809309cabc9f4e9cb89ce855d59b14681fdc0e1cc62ea26c4c'),
    ],
    'vad': [
        ('model_quant.onnx', 506744, '5289eb2aa3c9af2d7a4284bcfa7c3ceb81d360814ed4203239b6c5d0569da8a1'),
        ('config.yaml', 1215, '2ef334f2d7776edd86ed696296774f87550206c256bfabc597872ad861831589'),
        ('am.mvn', 8040, '6820fef9687708c4fc3fab2530179c8fcea6262daa25514380056cd8f6eb1754'),
    ],
    'nano': [
        ('model.pt', 2127426538, '81fec8616083c69377f3ceef36aba3655660ee0ca69a5d4a1e9810cd340ca499'),
        ('configuration.json', 398, 'b64a3a55d35bcbe2cf4d31f2d3ef25a423d3ba2ebff203298c27fa055f3c7612'),
        ('config.yaml', 3140, 'daed38ea6484f5650fb32cbd9069b9aa13880acaf2bcb1f0bf4be2712837917c'),
        ('multilingual.tiktoken', 907395, '747979631e813193436aabcff7c1c235d37de8097b71c563ec8b63b7a515c718'),
        ('Qwen3-0.6B/tokenizer.json', 11422654, 'aeb13307a71acd8fe81861d94ad54ab689df773318809eed3cbe794b4492dae4'),
        ('Qwen3-0.6B/config.json', 726, '660db3b73d788119c04535e48cf9be5f55bc3100841a718637ae695b442f27dd'),
        ('Qwen3-0.6B/tokenizer_config.json', 9732, 'd5d09f07b48c3086c508b30d1c9114bd1189145b74e982a265350c923acd8101'),
        ('Qwen3-0.6B/generation_config.json', 239, '2325da0f15bb848e018c5ae071b7943332e9f871d6b60e2ed22ca97d4cb993d2'),
        ('Qwen3-0.6B/merges.txt', 1671853, '8831e4f1a044471340f7c0a83d7bd71306a5b867e95fd870f74d0c5308a904d5'),
        ('Qwen3-0.6B/vocab.json', 2776833, 'ca10d7e9fb3ed18575dd1e277a2579c16d108e32f27439684afa0e10b1440910'),
    ],
    'sherpa': [
        ('model.int8.onnx', 239233841, 'c71f0ce00bec95b07744e116345e33d8cbbe08cef896382cf907bf4b51a2cd51'),
        ('tokens.txt', 315894, 'f449eb28dc567533d7fa59be34e2abca8784f771850c78a47fb731a31429a1dc'),
        ('LICENSE', 71, '221c6df10b0931a5629adad671ea48fb7747e034c414b6d2bfa275bc3dd4ea17'),
    ],
}

# 来源按推荐顺序排，魔搭在前；同一个模型任何一个来源的目录齐了就能用
# 魔搭的分支不是固定版本，靠上面的 sha256 核对；Qwen 在魔搭 master（54e4c71）和 HF 这个提交的文件逐字节一致
MODELS = {
    'qwen': dict(name='Qwen3-ASR 0.6B 8bit（MLX）', sources=[
        dict(hub='modelscope', repo_id='mlx-community/Qwen3-ASR-0.6B-8bit', revision='master'),
        dict(hub='huggingface', repo_id='mlx-community/Qwen3-ASR-0.6B-8bit', revision='89e96d92ba34aca20b3e29fb10cc284097d1219f'),
    ]),
    'vad': dict(name='FSMN-VAD（onnx 量化版）', sources=[
        dict(hub='modelscope', repo_id='iic/speech_fsmn_vad_zh-cn-16k-common-onnx', revision='master'),
    ]),
    'nano': dict(name='Fun-ASR-Nano-2512', sources=[
        dict(hub='modelscope', repo_id='FunAudioLLM/Fun-ASR-Nano-2512', revision='master'),
    ]),
    'sherpa': dict(name='SenseVoice INT8（sherpa-onnx）', sources=[
        dict(hub='huggingface', repo_id='csukuangfj/sherpa-onnx-sense-voice-zh-en-ja-ko-yue-2024-07-17',
             revision='2365baeacb507f821a0c8120fcee3d484dba7a07'),
    ]),
}


def huggingface_hub():
    """和 huggingface_hub 的规则一致；返回目录和起作用的环境变量"""
    for name in ['HF_HUB_CACHE', 'HUGGINGFACE_HUB_CACHE']:
        if os.environ.get(name):
            return Path(os.path.expandvars(os.environ[name])).expanduser(), name
    if os.environ.get('HF_HOME'):
        return Path(os.path.expandvars(os.environ['HF_HOME'])).expanduser() / 'hub', 'HF_HOME'
    if os.environ.get('XDG_CACHE_HOME'):
        return Path(os.environ['XDG_CACHE_HOME']).expanduser() / 'huggingface/hub', 'XDG_CACHE_HOME'
    return Path.home() / '.cache/huggingface/hub', None


def modelscope_models():
    """和 modelscope 的规则一致：MODELSCOPE_CACHE/models"""
    if os.environ.get('MODELSCOPE_CACHE'):
        return Path(os.environ['MODELSCOPE_CACHE']).expanduser() / 'models', 'MODELSCOPE_CACHE'
    return Path.home() / '.cache/modelscope/hub/models', None


def caches():
    hf, hf_env = huggingface_hub()
    ms, ms_env = modelscope_models()
    return dict(huggingface=dict(path=str(hf), env=hf_env, variables=['HF_HUB_CACHE', 'HF_HOME']),
                modelscope=dict(path=str(ms), env=ms_env, variables=['MODELSCOPE_CACHE']))


def source_path(source):
    owner, name = source['repo_id'].split('/')
    if source['hub'] == 'huggingface':
        return huggingface_hub()[0] / f'models--{owner}--{name}' / 'snapshots' / source['revision']
    # 魔搭把名字里的点号存成 ___，原名是指过去的软链接
    return modelscope_models()[0] / owner / name.replace('.', '___')


def file_url(source, name):
    if source['hub'] == 'huggingface':
        return f"https://huggingface.co/{source['repo_id']}/resolve/{source['revision']}/{name}"
    return f"https://modelscope.cn/models/{source['repo_id']}/resolve/{source['revision']}/{name}"


def missing_files(folder, key):
    """缺少、不可读或大小对不上的文件；不算哈希，太慢"""
    missing = []
    for name, size, _ in FILES[key]:
        path = Path(folder) / name
        try:
            valid = path.is_file() and path.stat().st_size == size and os.access(path, os.R_OK)
        except OSError:
            valid = False
        if not valid:
            missing.append(name)
    return missing


def locate(key):
    """返回能用的那个来源和目录；都不齐时返回推荐来源（第一个）和缺的文件"""
    found = []
    for source in MODELS[key]['sources']:
        folder = source_path(source)
        missing = missing_files(folder, key)
        if not missing:
            return source, folder, []
        found.append((len(missing), source, folder, missing))
    # 都不齐时优先报已经下了一部分的那个，接着下更省
    partial = [item for item in found if item[0] < len(FILES[key])]
    _, source, folder, missing = min(partial, key=lambda item: item[0]) if partial else found[0]
    return source, folder, missing


def path(key):
    return locate(key)[1]
