import json
import subprocess
import sys
from unittest.mock import mock_open, patch

import pytest

from databricks_platform.utils_create_azure_resources import (
    LoadJson,
    deploy_azure_resources,
    run_cmd,
)


TEST_JSON = {
    "parameters": {
        "TemplateFilePath": {"value": "main.bicep"},
        "TemplateParamFilePath": {"value": "development.json"},
        "location": {"value": "eastus"},
    }
}


def test_load_json():
    with patch("builtins.open", mock_open(read_data=json.dumps(TEST_JSON))):
        assert LoadJson().load_json() == TEST_JSON


def test_load_json_accessors():
    with patch.object(LoadJson, "load_json", return_value=TEST_JSON):
        load_json = LoadJson()
        assert load_json.get_template_file_path() == "main.bicep"
        assert load_json.get_param_file_path() == "development.json"
        assert load_json.get_location() == "eastus"


def test_run_cmd_success():
    result = run_cmd([sys.executable, "-c", "print('hello, world')"])
    assert result == ["hello, world"]


def test_run_cmd_error():
    with pytest.raises(RuntimeError):
        run_cmd([sys.executable, "-c", "raise SystemExit(1)"])


def test_deploy_azure_resources():
    with patch.object(LoadJson, "get_param_file_path", return_value="development.json"), \
            patch.object(LoadJson, "get_template_file_path", return_value="main.bicep"), \
            patch.object(LoadJson, "get_location", return_value="eastus"), \
            patch("databricks_platform.utils_create_azure_resources.run_cmd") as mock_run_cmd:
        deploy_azure_resources()

    mock_run_cmd.assert_called_once_with([
        "az", "deployment", "sub", "create",
        "--location", "eastus",
        "--template-file", "main.bicep",
        "--parameters", "development.json",
        "--name", "development",
        "--only-show-errors",
    ])
