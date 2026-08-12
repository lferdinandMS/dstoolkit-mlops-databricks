import json

import pytest

from mlops_framework import ProjectConfig
from mlops_framework.runner import run_stage


def test_project_config_requires_framework_identity():
    with pytest.raises(ValueError, match="model_name"):
        ProjectConfig.from_mapping({"project_name": "demo"})


def test_run_stage_validates_and_returns_model_neutral_result(tmp_path):
    config_path = tmp_path / "project.json"
    config_path.write_text(json.dumps({
        "project_name": "demo",
        "model_name": "demo-model",
        "mlflow_experiment": "/Shared/demo",
        "registry_name": "demo-model",
    }), encoding="utf-8")

    result = run_stage("train", str(config_path))

    assert result == {
        "project_name": "demo",
        "model_name": "demo-model",
        "stage": "train",
        "status": "framework_stage_ready",
    }


def test_run_stage_rejects_unknown_stage(tmp_path):
    config_path = tmp_path / "project.json"
    config_path.write_text("{}", encoding="utf-8")

    with pytest.raises(ValueError, match="Unsupported lifecycle stage"):
        run_stage("unknown", str(config_path))
