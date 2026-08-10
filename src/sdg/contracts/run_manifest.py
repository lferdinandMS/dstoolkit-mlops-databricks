from dataclasses import dataclass, field
from datetime import datetime, timezone
import json
from pathlib import Path
from typing import Any
from uuid import uuid4

from sdg.contracts.generation_result import GenerationResult
from sdg.contracts.validation_result import ValidationResult


@dataclass
class RunManifest:
    profile_name: str
    run_id: str = field(default_factory=lambda: str(uuid4()))
    generated_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    generation_results: list[GenerationResult] = field(default_factory=list)
    validation_results: list[ValidationResult] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        validations: dict[str, list[ValidationResult]] = {}
        for result in self.validation_results:
            validations.setdefault(result.dataset_name, []).append(result)

        datasets = []

        for result in self.generation_results:
            dataset_validations = validations.get(result.dataset_name, [])
            datasets.append(
                {
                    "name": result.dataset_name,
                    "row_count": result.row_count,
                    "validation_passed": (
                        all(validation.passed for validation in dataset_validations)
                        if dataset_validations
                        else False
                    ),
                    "validation_message": (
                        "; ".join(validation.message for validation in dataset_validations)
                        if dataset_validations
                        else "No validation result"
                    ),
                    "validations": [
                        {
                            "validator": validation.validator_name,
                            "passed": validation.passed,
                            "severity": validation.severity,
                            "message": validation.message,
                        }
                        for validation in dataset_validations
                    ],
                }
            )

        return {
            "run_id": self.run_id,
            "profile_name": self.profile_name,
            "generated_at": self.generated_at.isoformat().replace("+00:00", "Z"),
            "datasets": datasets,
        }

    def save(self, path: str | Path) -> None:
        destination = Path(path)
        destination.parent.mkdir(parents=True, exist_ok=True)
        destination.write_text(
            json.dumps(self.to_dict(), indent=2) + "\n",
            encoding="utf-8",
        )