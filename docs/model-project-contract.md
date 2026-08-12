# Model Project Contract

The framework is Databricks-first and model-agnostic. A customer model project
owns model-specific behavior; the framework owns promotion flow, environment
configuration, and shared deployment utilities.

## Azure architecture context

![Azure architecture](https://user-images.githubusercontent.com/108273509/207945308-14e4794e-e86b-4bee-aa21-088698983703.png)

## Architecture Mapping

- Development runs feature refresh and training.
- Staging runs validation and promotion checks around the same lifecycle.
- Production runs registration, deployment, and monitoring.
- MLflow is the tracking and registry boundary.
- Azure Databricks provides workflow execution.
- Azure identity, secrets, storage, and monitoring remain platform services.
- Azure Machine Learning is optional and is not required by the core contract.

The workflow in `databricks.yml` and `resources/framework.yml` is a demonstrable
skeleton. Its stages validate configuration and mark the framework boundary;
customer projects replace the stage runner with their implementation.

This architecture shows the operational boundary between the pluggable customer
model project and the shared Azure platform services used for identity, storage,
workflow execution, tracking, registry, and monitoring.

## MLOPs Lifecycle

```text
feature_refresh -> train -> register -> deploy -> monitor
```

A model project should expose one operation for each lifecycle stage:

```python
class CustomerModel:
    def feature_refresh(self) -> None: ...
    def train(self) -> None: ...
    def register(self) -> None: ...
    def deploy(self) -> None: ...
    def monitor(self) -> None: ...
```

The framework does not prescribe the model algorithm, feature engineering
implementation, serving implementation, or monitoring metric definitions.

## Configuration

Each project supplies configuration equivalent to
`mlops/framework_configs/demo-project.json`:

- `project_name`: stable project identifier
- `model_name`: MLflow model name
- `mlflow_experiment`: experiment path
- `registry_name`: registry name
- `feature_table`: optional feature table identifier
- `serving_endpoint`: optional serving endpoint identifier

## Framework module map

The shared framework code under `src/mlops_framework` is intentionally small and model-agnostic. It defines the contract and the execution shell, while the actual model logic lives in a customer-specific project implementation.

- `__init__.py`: package entry point. It exposes the public framework objects (`ProjectConfig`, `LifecycleContract`, and `run_stage`) so callers can import the framework cleanly.
- `config.py`: project configuration schema and validation. It defines `ProjectConfig` and verifies required values such as `project_name`, `model_name`, `mlflow_experiment`, and `registry_name` before a workflow stage can proceed.
- `contracts.py`: lifecycle contract. It defines the protocol that a customer model project must satisfy: `feature_refresh()`, `train()`, `register()`, `deploy()`, and `monitor()`. This is the boundary where the framework expects the customer project to implement each stage.
- `runner.py`: stage execution entry point. It validates the requested lifecycle stage, loads the JSON config file, creates a `ProjectConfig`, and returns a status payload. It is the generic execution layer that the Databricks job calls.

This package is not where the actual ML model code lives. It is the glue layer that enables a customer project to plug into a standard lifecycle without forcing a specific algorithm, training approach, or deployment pattern.

A customer project plugs in by creating its own model implementation that follows the contract and then pointing the framework at a matching project config. For example, a customer might define a `CustomerModel` class with `feature_refresh()`, `train()`, `register()`, `deploy()`, and `monitor()` methods that pull from their own feature store, train their selected algorithm, register the model to the configured MLflow registry, and expose a serving endpoint defined in the config; the shared framework then validates the requested stage and orchestrates the lifecycle, while the customer project owns the model-specific logic and deployment details.