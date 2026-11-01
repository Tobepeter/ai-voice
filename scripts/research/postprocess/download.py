"""从魔搭同名镜像下载候选模型到全局 ModelScope 缓存；从项目根运行

文件是否与 HF 固定 revision 一致由 verify.py 核对；国内网络下需绕开代理
"""
import json
import sys
import time
from pathlib import Path

from modelscope import snapshot_download

sys.path.insert(0, str(Path(__file__).parent))
from materials import OUT, load_models

OUT.mkdir(parents=True, exist_ok=True)
manifest = OUT / "models.json"
rows = {r["name"]: r for r in json.loads(manifest.read_text())} if manifest.exists() else {}
only = set(sys.argv[1:])
for m in load_models():
    name, repo, rev = m["name"], m["repo"], m["revision"]
    if only and name not in only:
        continue
    start = time.time()
    print("START", repo, flush=True)
    path = snapshot_download(repo)
    rows[name] = dict(name=name, repo=repo, hf_revision=rev, source="modelscope", path=path,
                      download_seconds=round(time.time() - start, 1))
    manifest.write_text(json.dumps(list(rows.values()), indent=2, ensure_ascii=False))
    print("DONE", repo, rows[name]["download_seconds"], flush=True)
