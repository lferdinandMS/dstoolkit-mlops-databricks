import json
from pathlib import Path
from typing import Dict

from mlops_framework.config import ProjectConfig


VALID_STAGES = {"feature_refresh", "train", "register", "deploy", "monitor"}


def run_stage(stage: str, config_path: str) -> Dict[str, str]:
    if stage not in VALID_STAGES:
        raise ValueError(f"Unsupported lifecycle stage: {stage}")

    config_values = json.loads(Path(config_path).read_text(encoding="utf-8"))
    config = ProjectConfig.from_mapping(config_values)
    result = {
        "project_name": config.project_name,
        "model_name": config.model_name,
        "stage": stage,
        "status": "framework_stage_ready",
    }
    print(json.dumps(result, sort_keys=True))
    return result
