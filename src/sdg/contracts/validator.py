from collections.abc import Mapping, Sequence
from typing import Any, Protocol

from sdg.contracts.profile import Profile
from sdg.contracts.validation_result import ValidationResult


class DatasetValidator(Protocol):
    name: str

    def validate(
        self,
        dataset_name: str,
        rows: Sequence[Mapping[str, Any]],
        profile: Profile,
    ) -> ValidationResult: ...
