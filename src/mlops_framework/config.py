from dataclasses import dataclass
from typing import Mapping, Optional, Tuple


@dataclass(frozen=True)
class ProjectConfig:
    """Configuration shared by a model project and framework workflows."""

    project_name: str
    model_name: str
    mlflow_experiment: str
    registry_name: str
    feature_table: Optional[str] = None
    serving_endpoint: Optional[str] = None
    lifecycle_stages: Tuple[str, ...] = (
        "feature_refresh",
        "train",
        "register",
        "deploy",
        "monitor",
    )

    @classmethod
    def from_mapping(cls, values: Mapping[str, object]) -> "ProjectConfig":
        required = ("project_name", "model_name", "mlflow_experiment", "registry_name")
        missing = [name for name in required if not values.get(name)]
        if missing:
            raise ValueError("Missing project configuration: " + ", ".join(missing))

        return cls(
            project_name=str(values["project_name"]),
            model_name=str(values["model_name"]),
            mlflow_experiment=str(values["mlflow_experiment"]),
            registry_name=str(values["registry_name"]),
            feature_table=_optional_string(values.get("feature_table")),
            serving_endpoint=_optional_string(values.get("serving_endpoint")),
        )


def _optional_string(value: object) -> Optional[str]:
    return str(value) if value else None
