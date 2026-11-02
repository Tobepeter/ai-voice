"""读取 configs/postprocess 下的物料、示范和候选模型；脚本均从项目根运行

环境变量 POSTPROCESS_CONF 可以指向别的配置目录（stt 用构建时的快照）
"""
import os
from pathlib import Path

import yaml

CONF = Path(os.environ.get("POSTPROCESS_CONF", "configs/postprocess"))
OUT = Path("data/outputs/postprocess")
EVIDENCE = Path("data/reports/postprocess-evidence")


def load_cases(name="cases"):
    """name 为 cases（通用短句）、verbose（啰嗦口语专项）或 request（输入像请求专项）"""
    data = yaml.safe_load((CONF / f"{name}.yaml").read_text())
    return [dict(case, category=cat["key"], must_not=case.get("must_not", []))
            for cat in data["categories"] for case in cat["cases"]]


def load_categories(name="cases"):
    return yaml.safe_load((CONF / f"{name}.yaml").read_text())["categories"]


def load_shots():
    return yaml.safe_load((CONF / "fewshot.yaml").read_text())["shots"]


def load_system_prompt():
    return (CONF / "prompt.txt").read_text().strip()


def load_models():
    return yaml.safe_load((CONF / "models.yaml").read_text())["models"]


def load_long():
    data = yaml.safe_load((CONF / "long.yaml").read_text())
    return [{**data["defaults"], **case} for case in data["cases"]]
