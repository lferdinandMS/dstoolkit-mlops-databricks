import re
from pathlib import Path
from typing import Any, Protocol

from sdg.contracts.generation_result_publisher import GenerationResultPublisher
from sdg.contracts.run_manifest import RunManifest


class TableWriter(Protocol):
    def write_table(
        self,
        table_name: str,
        rows: list[dict[str, Any]],
        mode: str,
    ) -> None: ...


class JsonManifestPublisher:
    def __init__(self, path: str | Path) -> None:
        self.path = Path(path)

    def publish(self, manifest: RunManifest) -> None:
        manifest.save(self.path)


class CompositePublisher:
    def __init__(self, publishers: list[GenerationResultPublisher]) -> None:
        self.publishers = publishers

    def publish(self, manifest: RunManifest) -> None:
        for publisher in self.publishers:
            publisher.publish(manifest)


class UnityCatalogPublisher:
    _IDENTIFIER_PATTERN = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$")
    _WRITE_MODES = frozenset({"append", "error", "errorifexists", "ignore", "overwrite"})
    _RUN_ID_FIELD = "_sdg_run_id"
    _PROFILE_FIELD = "_sdg_profile_name"
    _GENERATED_AT_FIELD = "_sdg_generated_at"

    def __init__(
        self,
        writer: TableWriter,
        catalog: str,
        schema: str,
        mode: str = "overwrite",
    ) -> None:
        self._validate_identifier(catalog, "catalog")
        self._validate_identifier(schema, "schema")
        if mode not in self._WRITE_MODES:
            raise ValueError(f"Unsupported table write mode: {mode}")

        self.writer = writer
        self.catalog = catalog
        self.schema = schema
        self.mode = mode

    def publish(self, manifest: RunManifest) -> None:
        dataset_names = [result.dataset_name for result in manifest.generation_results]
        for dataset_name in dataset_names:
            self._validate_identifier(dataset_name, "dataset")

        generated_at = manifest.generated_at.isoformat().replace("+00:00", "Z")
        for result in manifest.generation_results:
            table_name = f"{self.catalog}.{self.schema}.{result.dataset_name}"
            lineage_rows = [
                {
                    **dict(row),
                    self._RUN_ID_FIELD: manifest.run_id,
                    self._PROFILE_FIELD: manifest.profile_name,
                    self._GENERATED_AT_FIELD: generated_at,
                }
                for row in result.data
            ]
            self.writer.write_table(table_name, lineage_rows, self.mode)

    @classmethod
    def _validate_identifier(cls, value: str, label: str) -> None:
        if not cls._IDENTIFIER_PATTERN.fullmatch(value):
            raise ValueError(f"Invalid Unity Catalog {label} identifier: {value!r}")


class SparkTableWriter:
    def __init__(self, spark_session: Any) -> None:
        self.spark_session = spark_session

    def write_table(
        self,
        table_name: str,
        rows: list[dict[str, Any]],
        mode: str,
    ) -> None:
        self.spark_session.createDataFrame(rows).write.mode(mode).saveAsTable(table_name)