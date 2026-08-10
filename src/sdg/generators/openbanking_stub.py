from collections.abc import Mapping
from typing import Any

from sdg.contracts.generation_result import GenerationResult
from sdg.contracts.generator import Generator
from sdg.contracts.profile import Profile


class OpenBankingBalanceGeneratorStub(Generator):
    produces = "open_banking"
    depends_on = ("provider_balance",)

    def run(
        self,
        profile: Profile,
        context: Mapping[str, list[dict[str, Any]]],
    ) -> GenerationResult:
        balances = context["provider_balance"]
        rows = [
            {
                "account_id": "ACC001",
                "available_balance": balances[0]["closing_balance"],
                "as_of_date": balances[0]["date"],
            }
        ]
        return GenerationResult(dataset_name=self.produces, data=rows)