import logging

import pytest

from sdg.contracts.generation_result import GenerationResult
from sdg.contracts.generator import Generator
from sdg.contracts.profile import Profile
from sdg.contracts.validation_result import (
    SEVERITY_ERROR,
    SEVERITY_WARNING,
    ValidationResult,
)
from sdg.orchestrator import Orchestrator, ValidationFailedError
from sdg.validators import NonEmptyValidator


PROFILE = Profile(name="test")


class RowsGenerator(Generator):
    produces = "transactions"
    depends_on = ()

    def __init__(self, rows):
        self.rows = rows

    def run(self, profile, context):
        return GenerationResult(dataset_name=self.produces, data=self.rows)


class AlwaysFailsValidator:
    name = "always_fails"

    def __init__(self, severity=SEVERITY_ERROR):
        self.severity = severity

    def validate(self, dataset_name, rows, profile):
        return ValidationResult(
            dataset_name=dataset_name,
            passed=False,
            message="nope",
            validator_name=self.name,
            severity=self.severity,
        )


class TestNonEmptyValidator:
    def test_reports_row_count(self):
        result = NonEmptyValidator().validate("transactions", [{"a": 1}], PROFILE)

        assert result.passed
        assert result.message == "Generated 1 rows"
        assert result.validator_name == "non_empty"
        assert result.severity == SEVERITY_ERROR

    def test_fails_on_no_rows(self):
        assert not NonEmptyValidator().validate("transactions", [], PROFILE).passed


class TestOrchestratorValidation:
    def test_every_dataset_is_checked_for_emptiness_by_default(self):
        manifest = Orchestrator([RowsGenerator([{"txn_id": "T1"}])]).run(PROFILE)

        dataset = manifest.to_dict()["datasets"][0]

        assert dataset["validation_passed"] is True
        assert [entry["validator"] for entry in dataset["validations"]] == ["non_empty"]

    def test_empty_dataset_blocks_the_run(self):
        with pytest.raises(ValidationFailedError, match="transactions"):
            Orchestrator([RowsGenerator([])]).run(PROFILE)

    def test_injected_validators_replace_the_defaults(self):
        orchestrator = Orchestrator(
            [RowsGenerator([{"txn_id": "T1"}])],
            validators={"transactions": (AlwaysFailsValidator(),)},
        )

        with pytest.raises(ValidationFailedError, match="transactions"):
            orchestrator.run(PROFILE)

    def test_dataset_absent_from_the_mapping_is_not_validated(self):
        manifest = Orchestrator([RowsGenerator([])], validators={}).run(PROFILE)

        assert manifest.validation_results == []

    def test_manifest_records_every_validator_for_a_dataset(self):
        orchestrator = Orchestrator(
            [RowsGenerator([{"txn_id": "T1"}])],
            validators={
                "transactions": (
                    NonEmptyValidator(),
                    AlwaysFailsValidator(severity=SEVERITY_WARNING),
                )
            },
        )

        manifest = orchestrator.run(PROFILE)
        dataset = manifest.to_dict()["datasets"][0]

        assert [entry["validator"] for entry in dataset["validations"]] == [
            "non_empty",
            "always_fails",
        ]

    def test_warning_severity_is_recorded_without_failing_the_run(self, caplog):
        orchestrator = Orchestrator(
            [RowsGenerator([{"txn_id": "T1"}])],
            validators={
                "transactions": (AlwaysFailsValidator(severity=SEVERITY_WARNING),)
            },
        )

        with caplog.at_level(logging.WARNING, logger="sdg.orchestrator"):
            manifest = orchestrator.run(PROFILE)

        assert [result.severity for result in manifest.validation_results] == [
            SEVERITY_WARNING
        ]
        assert any("validation_failed" in message for message in caplog.messages)


class TestFailFast:
    class EmptyGenerator(Generator):
        produces = "transactions"
        depends_on = ()

        def run(self, profile, context):
            return GenerationResult(dataset_name=self.produces, data=[])

    class DownstreamGenerator(Generator):
        produces = "psp_settlements"
        depends_on = ("transactions",)
        executed = False

        def run(self, profile, context):
            type(self).executed = True
            return GenerationResult(dataset_name=self.produces, data=[{"value": 1}])

    def _generators(self):
        downstream = type(
            "TrackedDownstream",
            (TestFailFast.DownstreamGenerator,),
            {"executed": False},
        )()
        return [TestFailFast.EmptyGenerator(), downstream], downstream

    def test_collect_all_runs_downstream_and_reports_every_failure(self):
        generators, downstream = self._generators()

        with pytest.raises(ValidationFailedError) as error:
            Orchestrator(generators).run(Profile(name="test"))

        assert type(downstream).executed is True
        assert str(error.value) == "Validation failed for dataset(s): transactions"

    def test_fail_fast_stops_before_downstream_generators(self):
        generators, downstream = self._generators()

        with pytest.raises(ValidationFailedError, match="transactions"):
            Orchestrator(generators).run(Profile(name="test", fail_fast=True))

        assert type(downstream).executed is False
