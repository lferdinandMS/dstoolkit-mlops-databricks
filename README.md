# Synthetic Data Orchestrator POC

A local, Python-only proof of concept for dependency-aware synthetic data
generation. The repository intentionally uses stub generators and lightweight
dataclass contracts while the orchestration model is being validated.

## Architecture

Each generator declares the dataset it `produces` and its `depends_on`
datasets. `DependencyGraph` validates those declarations and computes execution
order. `Orchestrator` then runs each generator, passes prior datasets through a
shared context, checks the returned dataset name, records basic validation, and
builds a `RunManifest`.

Application composition follows this flow:

```text
ProfileProvider -> Orchestrator -> GenerationResultPublisher
```

The provider can compose a `Profile` from an external source. The publisher can
write the local JSON manifest or send each generated dataset to a Unity Catalog
table. Neither concern is coupled to `Orchestrator`.

The main package areas are:

- `src/sdg/contracts`: shared generator, profile, result, and manifest contracts.
- `src/sdg/generators`: synthetic dataset stubs.
- `src/sdg/dependency_graph.py`: dependency validation and ordering.
- `src/sdg/orchestrator.py`: execution and result collection.
- `src/sdg/profile_providers.py`: default profile composition.
- `src/sdg/publishers.py`: JSON and Unity Catalog output adapters.
- `src/sdg/application.py`: provider, orchestration, and publisher coordination.
- `src/sdg/cli.py`: runtime configuration, logging setup, and local entry point.
- `tests`: pytest coverage for ordering, contracts, output, and generators.

## Setup

Create or activate a Python 3.10+ environment, then install the package and its
development tools:

```powershell
python -m pip install -e ".[dev]"
```

## Run

Run the installed command with defaults:

```powershell
sdg-run
```

The source checkout wrapper remains available:

```powershell
$env:PYTHONPATH = "src"
python .\scripts\run_local.py
```

Runtime settings use the precedence `command line > environment > default`:

| Command option | Environment variable | Default |
| --- | --- | --- |
| `--profile` | `SDG_PROFILE` | `stable_growth` |
| `--output` | `SDG_OUTPUT` | `manifest.json` |
| `--publisher` | `SDG_PUBLISHER` | `json` |
| `--catalog` | `SDG_CATALOG` | none |
| `--schema` | `SDG_SCHEMA` | none |
| `--write-mode` | `SDG_WRITE_MODE` | `overwrite` |
| `--log-level` | `SDG_LOG_LEVEL` | `INFO` |

For example:

```powershell
sdg-run --profile regression --output artifacts\manifest.json --log-level DEBUG
```

### Unity Catalog

Run the command from a Databricks or PySpark runtime configured to access the
target Unity Catalog. Each generated dataset is written to
`catalog.schema.dataset_name`:

```powershell
sdg-run --profile regression --publisher unity-catalog `
  --catalog synthetic --schema payments --write-mode overwrite
```

The Unity Catalog publisher lazily uses the active Spark session. Authentication
and workspace connectivity belong to the Databricks runtime; credentials are not
accepted as command-line options. Local JSON use does not require PySpark.

### External profile composition

Integrations can provide their own profile builder and publisher without using
CLI-specific construction:

```python
from sdg.application import GenerationApplication
from sdg.orchestrator import Orchestrator

application = GenerationApplication(
    profile_provider=my_profile_provider,
    orchestrator=Orchestrator(generators),
    publisher=my_publisher,
)
manifest = application.run("regression")
```

`my_profile_provider.get_profile(name)` must return a `Profile`, and
`my_publisher.publish(manifest)` receives the completed `RunManifest`.

## Test

```powershell
python -m pytest
```

Tests mirror the `sdg` behavior by module as the suite grows. Put reusable
fixtures in `tests/conftest.py`; keep fixtures local when only one module needs
them.

## Conventions

- Add generators by implementing `Generator` and declaring `produces` and
  `depends_on`; do not manually encode execution order.
- Keep runtime configuration in CLI options or `SDG_*` environment variables.
  Do not hardcode environment-specific paths or profile names in generators.
- Keep profile acquisition and output persistence behind their provider and
  publisher contracts; do not add infrastructure dependencies to `Orchestrator`.
- Configure logging only at the application boundary. Library modules create a
  module logger and emit key-value messages without changing global handlers.
- Keep generated datasets JSON-compatible because they flow through the shared
  context and may be persisted later.
- Keep the current dataclass contracts lightweight while generators remain
  stubs. Introduce schema validation only when external data or stable public
  contracts make that enforcement useful.