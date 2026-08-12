# MLOps for Databricks

This repository is a Databricks-first MLOps framework scaffold for promoting a customer model project through the standard lifecycle:

```text
feature_refresh -> train -> register -> deploy -> monitor
```

It provides the shared project contract, config model, deployment and automation assets, and operational scaffolding needed to plug in a model-specific implementation without forcing a single algorithm or serving pattern.

## What this repo contains

- Databricks/Azure deployment and environment configuration
- Lifecycle contract and generic project config under [src/mlops_framework](src/mlops_framework)
- Framework workflow resources under [resources](resources)
- Infrastructure definitions under [infrastructure](infrastructure)
- Documentation and architecture guidance under [docs](docs)

## Core contract

The actual model project boundary is defined in [docs/model-project-contract.md](docs/model-project-contract.md).

That document describes:
- the lifecycle stages
- the split between framework-owned and customer-owned responsibilities
- the model project contract expected by the framework
- the architecture and operational context for Databricks, MLflow, and Azure services

## Layout

- [src/mlops_framework](src/mlops_framework): shared framework objects and lifecycle runner
- [resources](resources): framework config and workflow definitions
- [infrastructure](infrastructure): Azure and Databricks provisioning assets
- [docs](docs): architecture and project-contract reference material
- [test](test): repository validation tests for the framework layer and platform utilities

## Typical usage

A customer model project implements the lifecycle contract and supplies its own model logic. The framework validates the stage, loads project config, and orchestrates the lifecycle while the customer project provides the model-specific operations.

See [docs/model-project-contract.md](docs/model-project-contract.md) for the formal contract and responsibility boundary.

## Validation

Run the repository test suite from the project root:

```powershell
.\.venv\Scripts\python.exe -m pytest test -q
```

