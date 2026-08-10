from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True)
class GenerationResult:
    dataset_name: str
    data: list[dict[str, Any]]

    @property
    def row_count(self) -> int:
        return len(self.data)