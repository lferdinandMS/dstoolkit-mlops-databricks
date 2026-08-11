import json
from datetime import datetime, timezone
import logging

import pytest

from sdg.contracts.generation_result import GenerationResult
from sdg.contracts.generator import Generator
from sdg.contracts.profile import Profile
from sdg.dependency_graph import (
    CircularDependencyError,
    DuplicateProducerError,
    InvalidDependencyDeclarationError,
    MissingProducerError,
)
from sdg.generators.openbanking_stub import OpenBankingBalanceGeneratorStub
from sdg.generators.providerbalance_stub import ProviderBalanceGeneratorStub
from sdg.generators.pspgenerator_stub import PSPGeneratorStub
from sdg.generators.transaction_stub import TransactionGenerator
from sdg.orchestrator import GenerationContractError, Orchestrator, ValidationFailedError


class StaticGenerator(Generator):
    def run(self, profile, context):
        return GenerationResult(dataset_name=self.produces, data=[{"value": 1}])


class TestOrchestration:
    def test_provider_balance_timestamp_is_generated_at_runtime(self):
        before = datetime.now(timezone.utc)
        result = ProviderBalanceGeneratorStub().run(
            Profile(name="test"),
            {"psp_settlements": [{"net_amount": 100.0}]},
        )
        after = datetime.now(timezone.utc)

        timestamp = datetime.fromisoformat(result.data[0]["timestamp"])
        assert before <= timestamp <= after

    def test_shuffled_generators_run_in_dependency_order(self, caplog):
        orchestrator = Orchestrator(
            [
                OpenBankingBalanceGeneratorStub(),
                PSPGeneratorStub(),
                TransactionGenerator(),
                ProviderBalanceGeneratorStub(),
            ]
        )

        with caplog.at_level(logging.INFO, logger="sdg.orchestrator"):
            manifest = orchestrator.run(Profile(name="test"))

        assert [result.dataset_name for result in manifest.generation_results] == [
            "transactions",
            "psp_settlements",
            "provider_balance",
            "open_banking",
        ]
        assert all(result.passed for result in manifest.validation_results)
        assert "orchestration_completed profile=test" in caplog.messages

    def test_manifest_is_valid_json(self, tmp_path):
        manifest = Orchestrator([TransactionGenerator()]).run(Profile(name="test"))
        path = tmp_path / "manifest.json"

        manifest.save(path)
        saved = json.loads(path.read_text(encoding="utf-8"))

        assert saved["profile_name"] == "test"
        assert saved["datasets"][0]["row_count"] == 2
        assert saved["datasets"][0]["validation_passed"] is True

    def test_missing_producer_is_rejected(self):
        class Consumer(StaticGenerator):
            produces = "consumer"
            depends_on = ("missing",)

        with pytest.raises(MissingProducerError, match="missing"):
            Orchestrator([Consumer()])

    def test_duplicate_producer_is_rejected(self):
        class First(StaticGenerator):
            produces = "shared"

        class Second(StaticGenerator):
            produces = "shared"

        with pytest.raises(DuplicateProducerError, match="shared"):
            Orchestrator([First(), Second()])

    def test_cycle_is_rejected(self):
        class First(StaticGenerator):
            produces = "first"
            depends_on = ("second",)

        class Second(StaticGenerator):
            produces = "second"
            depends_on = ("first",)

        with pytest.raises(CircularDependencyError, match="first, second"):
            Orchestrator([First(), Second()])

    def test_mismatched_result_name_is_rejected(self):
        class InvalidGenerator(StaticGenerator):
            produces = "declared"

            def run(self, profile, context):
                return GenerationResult(dataset_name="actual", data=[{"value": 1}])

        with pytest.raises(GenerationContractError, match="declared.*actual"):
            Orchestrator([InvalidGenerator()]).run(Profile(name="test"))

    def test_generator_cannot_read_undeclared_dependency(self):
        class First(StaticGenerator):
            produces = "First"

        class Second(StaticGenerator):
            produces = "second"

        class InvalidReader(Generator):
            produces = "invalid"
            depends_on = ("second",)

            def run(self, profile, context):
                context["first"]
                return GenerationResult(dataset_name=self.produces, data=[{"value": 1}])

        with pytest.raises(KeyError, match="first"):
            Orchestrator([First(), Second(), InvalidReader()]).run(Profile(name="test"))

    def test_validation_failure_raises_error(self):
        class EmptyGenerator(Generator):
            produces = "empty"
            depends_on = ()

            def run(self, profile, context):
                return GenerationResult(dataset_name=self.produces, data=[])

        with pytest.raises(ValidationFailedError, match="empty"):
            Orchestrator([EmptyGenerator()]).run(Profile(name="test"))

    def test_result_data_isolated_from_later_mutation(self):
        class Source(Generator):
            produces = "source"
            depends_on = ()

            def run(self, profile, context):
                return GenerationResult(dataset_name=self.produces, data=[{"value": 1}])

        class Mutator(Generator):
            produces = "mutator"
            depends_on = ("source",)

            def run(self, profile, context):
                context["source"][0]["value"] = 999
                return GenerationResult(dataset_name=self.produces, data=[{"value": 2}])

        manifest = Orchestrator([Mutator(), Source()]).run(Profile(name="test"))
        first = manifest.generation_results[0]
        assert first.dataset_name == "source"
        assert first.data[0]["value"] == 1

    def test_string_depends_on_is_rejected(self):
        class InvalidDependsOn(StaticGenerator):
            produces = "invalid"
            depends_on = "transactions"

        with pytest.raises(InvalidDependencyDeclarationError, match="depends_on"):
            Orchestrator([InvalidDependsOn()])