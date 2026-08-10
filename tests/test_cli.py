from pathlib import Path
import tempfile

import pytest

import sdg.cli as cli
from sdg.cli import (
    RUNTIME_FAILURE_EXIT_CODE,
    SUCCESS_EXIT_CODE,
    VALIDATION_FAILURE_EXIT_CODE,
    create_publisher,
    main,
    parse_args,
)
from sdg.contracts.generation_result import GenerationResult
from sdg.contracts.profile import Profile
from sdg.contracts.run_manifest import RunManifest
from sdg.orchestrator import ValidationFailedError


def test_cli_uses_environment_defaults(monkeypatch):
    monkeypatch.setenv("SDG_PROFILE", "environment_profile")
    monkeypatch.setenv("SDG_OUTPUT", "artifacts/environment.json")
    monkeypatch.setenv("SDG_LOG_LEVEL", "warning")

    args = parse_args([])

    assert args.profile == "environment_profile"
    assert args.output == Path("artifacts/environment.json")
    assert args.publisher == "json"
    assert args.log_level == "WARNING"


def test_cli_options_override_environment(monkeypatch):
    monkeypatch.setenv("SDG_PROFILE", "environment_profile")

    args = parse_args(["--profile", "command_profile", "--output", "result.json"])

    assert args.profile == "command_profile"
    assert args.output == Path("result.json")


def test_cli_reads_unity_catalog_target_from_environment(monkeypatch):
    monkeypatch.setenv("SDG_PUBLISHER", "unity-catalog")
    monkeypatch.setenv("SDG_CATALOG", "synthetic")
    monkeypatch.setenv("SDG_SCHEMA", "payments")
    monkeypatch.setenv("SDG_WRITE_MODE", "append")

    args = parse_args([])

    assert args.publisher == "unity-catalog"
    assert args.catalog == "synthetic"
    assert args.schema == "payments"
    assert args.write_mode == "append"


def test_cli_requires_complete_unity_catalog_target():
    with pytest.raises(SystemExit):
        parse_args(["--publisher", "unity-catalog", "--catalog", "synthetic"])


def test_main_accepts_external_profile_provider_and_publisher():
    class ComposedProfileProvider:
        def get_profile(self, profile_name: str) -> Profile:
            assert profile_name == "requested"
            return Profile(name="externally_composed", seed=99)

    class RecordingPublisher:
        manifest: RunManifest | None = None

        def publish(self, manifest: RunManifest) -> None:
            self.manifest = manifest

    publisher = RecordingPublisher()

    exit_code = main(
        ["--profile", "requested"],
        profile_provider=ComposedProfileProvider(),
        publisher=publisher,
    )

    assert exit_code == SUCCESS_EXIT_CODE
    assert publisher.manifest is not None
    assert publisher.manifest.profile_name == "externally_composed"


def test_cli_rejects_unity_catalog_options_for_json_publisher():
    with pytest.raises(SystemExit):
        parse_args(["--publisher", "json", "--catalog", "synthetic"])


def test_main_returns_validation_failure_exit_code():
    class ValidationFailingPublisher:
        def publish(self, manifest: RunManifest) -> None:
            raise ValidationFailedError("validation failed")

    exit_code = main(
        ["--profile", "requested"],
        publisher=ValidationFailingPublisher(),
    )

    assert exit_code == VALIDATION_FAILURE_EXIT_CODE


def test_main_returns_runtime_failure_exit_code():
    class ComposedProfileProvider:
        def get_profile(self, profile_name: str) -> Profile:
            return Profile(name="profile")

    class RuntimeFailingPublisher:
        def publish(self, manifest: RunManifest) -> None:
            raise RuntimeError("runtime failure")

    exit_code = main(
        ["--profile", "requested"],
        profile_provider=ComposedProfileProvider(),
        publisher=RuntimeFailingPublisher(),
    )

    assert exit_code == RUNTIME_FAILURE_EXIT_CODE


def test_unity_catalog_publisher_path_also_writes_manifest_file(monkeypatch):
    writes: list[tuple[str, list[dict[str, object]], str]] = []

    class FakeSparkTableWriter:
        def __init__(self, spark_session) -> None:
            self.spark_session = spark_session

        def write_table(self, table_name, rows, mode) -> None:
            writes.append((table_name, rows, mode))

    monkeypatch.setattr(cli, "_get_spark_session", lambda: object())
    monkeypatch.setattr(cli, "SparkTableWriter", FakeSparkTableWriter)

    with tempfile.TemporaryDirectory() as directory:
        output = Path(directory) / "manifest.json"
        args = parse_args(
            [
                "--publisher",
                "unity-catalog",
                "--catalog",
                "synthetic",
                "--schema",
                "payments",
                "--output",
                str(output),
            ]
        )
        publisher = create_publisher(args)
        manifest = RunManifest(
            profile_name="profile",
            generation_results=[GenerationResult("transactions", [{"id": 1}])],
        )

        publisher.publish(manifest)

        assert output.exists()
        assert writes[0][0] == "synthetic.payments.transactions"