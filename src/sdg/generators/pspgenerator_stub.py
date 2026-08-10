from collections.abc import Mapping
from typing import Any

from sdg.contracts.generation_result import GenerationResult
from sdg.contracts.generator import Generator
from sdg.contracts.profile import Profile


class PSPGeneratorStub(Generator):
    produces = "psp_settlements"
    depends_on = ("transactions",)

    def run(
        self,
        profile: Profile,
        context: Mapping[str, list[dict[str, Any]]],
    ) -> GenerationResult:
        transactions = context["transactions"]
        gross_amount = sum(row["amount"] for row in transactions)
        fee_amount = round(gross_amount * 0.015, 2)
        rows = [
            {
                "settlement_id": "SET001",
                "txn_count": len(transactions),
                "gross_amount": gross_amount,
                "fee_amount": fee_amount,
                "net_amount": gross_amount - fee_amount,
            }
        ]
        return GenerationResult(dataset_name=self.produces, data=rows)