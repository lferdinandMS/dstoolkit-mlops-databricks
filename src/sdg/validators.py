"""Built-in dataset validators.

To add one: implement `DatasetValidator` (a `name` attribute and a `validate` method
returning a `ValidationResult`), then map it to a dataset in the composition root.
Row shape and types belong to the generator's schema; validators here check properties
of the collection that no single row can express.
"""

from collections.abc import Mapping, Sequence
from typing import Any

from sdg.contracts.profile import Profile
from sdg.contracts.validation_result import SEVERITY_ERROR, ValidationResult


class NonEmptyValidator:
    name = "non_empty"

    def __init__(self, severity: str = SEVERITY_ERROR) -> None:
        self.severity = severity

    def validate(
        self,
        dataset_name: str,
        rows: Sequence[Mapping[str, Any]],
        profile: Profile,
    ) -> ValidationResult:
        row_count = len(rows)
        return ValidationResult(
            dataset_name=dataset_name,
            passed=row_count > 0,
            message=f"Generated {row_count} rows",
            validator_name=self.name,
            severity=self.severity,
        )
