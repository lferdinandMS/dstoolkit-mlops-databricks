import json

import pytest

from sdg.contracts.generation_result import GenerationResult
from sdg.contracts.run_manifest import RunManifest
from sdg.publishers import JsonManifestPublisher, UnityCatalogPublisher


class RecordingTableWriter:
    def __init__(self) -> None:
        self.writes: list[tuple[str, list[dict[str, object]], str]] = []

    def write_table(
        self,
        table_name: str,
        rows: list[dict[str, object]],
        mode: str,
    ) -> None:
        self.writes.append((table_name, rows, mode))


def test_unity_catalog_publisher_writes_each_dataset_to_three_part_name():
    writer = RecordingTableWriter()
    manifest = RunManifest(
        run_id="run-123",
        profile_name="profile",
        generation_results=[
            GenerationResult("balances", [{"account_id": "a1"}]),
            GenerationResult("transactions", [{"transaction_id": "t1"}]),
        ],
    )
    generated_at = manifest.generated_at.isoformat().replace("+00:00", "Z")

    UnityCatalogPublisher(
        writer=writer,
        catalog="synthetic",
        schema="payments",
        mode="append",
    ).publish(manifest)

    assert writer.writes == [
        (
            "synthetic.payments.balances",
            [
                {
                    "account_id": "a1",
                    "_sdg_run_id": "run-123",
                    "_sdg_profile_name": "profile",
                    "_sdg_generated_at": generated_at,
                }
            ],
            "append",
        ),
        (
            "synthetic.payments.transactions",
            [
                {
                    "transaction_id": "t1",
                    "_sdg_run_id": "run-123",
                    "_sdg_profile_name": "profile",
                    "_sdg_generated_at": generated_at,
                }
            ],
            "append",
        ),
    ]


def test_json_manifest_publisher_writes_manifest_json(tmp_path):
    manifest = RunManifest(
        profile_name="profile",
        generation_results=[GenerationResult("dataset", [{"value": 1}])],
    )
    output_path = tmp_path / "nested" / "manifest.json"

    JsonManifestPublisher(output_path).publish(manifest)

    saved = json.loads(output_path.read_text(encoding="utf-8"))
    assert saved["profile_name"] == "profile"
    assert saved["datasets"][0]["name"] == "dataset"


def test_unity_catalog_prevalidates_all_dataset_names_before_writing():
    writer = RecordingTableWriter()
    manifest = RunManifest(
        profile_name="profile",
        generation_results=[
            GenerationResult("valid", [{"id": 1}]),
            GenerationResult("bad.dataset", [{"id": 2}]),
        ],
    )

    publisher = UnityCatalogPublisher(writer=writer, catalog="synthetic", schema="payments")

    with pytest.raises(ValueError, match="dataset identifier"):
        publisher.publish(manifest)

    assert writer.writes == []


@pytest.mark.parametrize("catalog,schema", [("bad-name", "valid"), ("valid", "bad.name")])
def test_unity_catalog_publisher_rejects_invalid_target_identifiers(catalog, schema):
    with pytest.raises(ValueError, match="Invalid Unity Catalog"):
        UnityCatalogPublisher(RecordingTableWriter(), catalog, schema)


def test_unity_catalog_publisher_rejects_invalid_dataset_identifier():
    publisher = UnityCatalogPublisher(RecordingTableWriter(), "catalog", "schema")
    manifest = RunManifest(
        profile_name="profile",
        generation_results=[GenerationResult("bad.dataset", [{"id": 1}])],
    )

    with pytest.raises(ValueError, match="dataset identifier"):
        publisher.publish(manifest)