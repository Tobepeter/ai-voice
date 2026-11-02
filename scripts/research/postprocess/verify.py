"""核对魔搭下载的文件与 HF 固定 revision 是否逐个一致；从项目根运行（需能访问 HF API）

LFS 文件比 sha256，普通文件比 git blob sha1；魔搭额外的 configuration.json 不计
.gitattributes / README.md 不参与推理，只单独记为说明文件差异
"""
import hashlib
import json
import sys
from pathlib import Path

from huggingface_hub import HfApi

sys.path.insert(0, str(Path(__file__).parent))
from materials import OUT

api = HfApi()
DOCS = {".gitattributes", "README.md"}


def digest(path, kind):
    h = hashlib.sha256() if kind == "sha256" else hashlib.sha1(b"blob %d\0" % path.stat().st_size)
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


report = []
for row in json.loads((OUT / "models.json").read_text()):
    info = api.model_info(row["repo"], revision=row["hf_revision"], files_metadata=True)
    bad, docs = [], []
    for s in info.siblings:
        local = Path(row.get("source_path", row["path"])) / s.rfilename
        sink = docs if s.rfilename in DOCS else bad
        if not local.exists():
            sink.append(f"missing {s.rfilename}")
        elif s.lfs:
            if digest(local, "sha256") != s.lfs.sha256:
                sink.append(f"sha256 {s.rfilename}")
        elif digest(local, "sha1") != s.blob_id:
            sink.append(f"blob {s.rfilename}")
    report.append(dict(name=row["name"], files=len(info.siblings), mismatches=bad, doc_diffs=docs))
    print(row["name"], "OK" if not bad else bad, docs or "", flush=True)

(OUT / "verify.json").write_text(json.dumps(report, indent=2, ensure_ascii=False))
sys.exit(1 if any(r["mismatches"] for r in report) else 0)
