from collections.abc import Mapping
from datetime import datetime, timezone
from typing import Any

from sdg.contracts.generation_result import GenerationResult
from sdg.contracts.generator import Generator
from sdg.contracts.profile import Profile


class ProviderBalanceGeneratorStub(Generator):
    produces = "provider_balance"
    depends_on = ("psp_settlements",)

    def run(
        self,
        profile: Profile,
        context: Mapping[str, list[dict[str, Any]]],
    ) -> GenerationResult:
        settlements = context["psp_settlements"]
        opening_balance = 50000.00
        net_settlement_amount = sum(row["net_amount"] for row in settlements)
        
        closing_balance = round(opening_balance + net_settlement_amount, 2)
        rows = [
            {
                "date": "2026-01-01",
                "opening_balance": opening_balance,
                "closing_balance": closing_balance,
                "settlement_count": len(settlements),
                "timestamp": datetime.now(timezone.utc).isoformat(),
            }
        ]
        return GenerationResult(dataset_name=self.produces, data=rows)