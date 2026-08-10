from collections.abc import Mapping
from typing import Any

from sdg.contracts.generation_result import GenerationResult
from sdg.contracts.generator import Generator
from sdg.contracts.profile import Profile


class TransactionGenerator(Generator):
    produces = "transactions"
    depends_on = ()

    def run(
        self,
        profile: Profile,
        context: Mapping[str, list[dict[str, Any]]],
    ) -> GenerationResult:
        rows = [
            {"txn_id": "TXN001", "amount": 100.00},
            {"txn_id": "TXN002", "amount": 250.00},
        ]
        return GenerationResult(dataset_name=self.produces, data=rows)