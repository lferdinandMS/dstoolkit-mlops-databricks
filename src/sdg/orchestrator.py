import logging
from collections.abc import Mapping, Sequence
from typing import Any

from sdg.contracts.generator import Generator
from sdg.contracts.profile import Profile
from sdg.contracts.run_manifest import RunManifest
from sdg.contracts.validator import DatasetValidator
from sdg.dependency_graph import DependencyGraph
from sdg.validators import NonEmptyValidator


logger = logging.getLogger(__name__)


class GenerationContractError(ValueError):
    """Raised when a generator returns a result that violates its contract."""


class ValidationFailedError(ValueError):
    """Raised when one or more generated datasets fail validation."""


def _clone_rows(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    return [dict(row) for row in rows]


def _raise_validation_failure(manifest: RunManifest) -> None:
    failed: list[str] = []
    for validation in manifest.validation_results:
        if validation.blocks_run and validation.dataset_name not in failed:
            failed.append(validation.dataset_name)
    raise ValidationFailedError(f"Validation failed for dataset(s): {', '.join(failed)}")


class Orchestrator:
    def __init__(
        self,
        generators: list[Generator],
        validators: Mapping[str, Sequence[(DatasetValidator)]] | None = None,
    ) -> None:
        self.generators = DependencyGraph().sort(generators)
        self.validators: dict[str, tuple[DatasetValidator, ...]] = (
            {generator.produces: (NonEmptyValidator(),) for generator in self.generators}
            if validators is None
            else {dataset: tuple(items) for dataset, items in validators.items()}
        )

    def run(self, profile: Profile) -> RunManifest:
        manifest = RunManifest(profile_name=profile.name)
        context: dict[str, list[dict[str, Any]]] = {}

        logger.info("orchestration_started profile=%s", profile.name)

        for generator in self.generators:
            generator_name = type(generator).__name__
            logger.info("generator_started generator=%s", generator_name)

            visible_context = {
                dependency: _clone_rows(context[dependency])
                for dependency in generator.depends_on
            }

            result = generator.run(profile, visible_context)
            if result.dataset_name != generator.produces:
                raise GenerationContractError(
                    f"{generator_name} declares '{generator.produces}' but returned "
                    f"'{result.dataset_name}'"
                )

            result_rows = _clone_rows(result.data)
            context[result.dataset_name] = result_rows
            manifest.generation_results.append(
                type(result)(dataset_name=result.dataset_name, data=result_rows)
            )

            dataset_validations = [
                validator.validate(result.dataset_name, result_rows, profile)
                for validator in self.validators.get(result.dataset_name, ())
            ]
            manifest.validation_results.extend(dataset_validations)
            for validation in dataset_validations:
                if not validation.passed:
                    logger.warning(
                        "validation_failed dataset=%s validator=%s severity=%s detail=%s",
                        validation.dataset_name,
                        validation.validator_name,
                        validation.severity,
                        validation.message,
                    )

            logger.info(
                "generator_completed generator=%s dataset=%s row_count=%d",
                generator_name,
                result.dataset_name,
                result.row_count,
            )

            if profile.fail_fast and any(
                validation.blocks_run for validation in dataset_validations
            ):
                _raise_validation_failure(manifest)

        if any(validation.blocks_run for validation in manifest.validation_results):
            _raise_validation_failure(manifest)

        logger.info("orchestration_completed profile=%s", profile.name)
        return manifest