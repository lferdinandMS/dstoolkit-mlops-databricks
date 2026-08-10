from dataclasses import dataclass


SEVERITY_ERROR = "error"
SEVERITY_WARNING = "warning"
VALID_SEVERITIES = frozenset({SEVERITY_ERROR, SEVERITY_WARNING})


@dataclass(frozen=True)
class ValidationResult:
    dataset_name: str
    passed: bool
    message: str
    validator_name: str = ""
    severity: str = SEVERITY_ERROR

    @property
    def blocks_run(self) -> bool:
        return not self.passed and self.severity == SEVERITY_ERROR