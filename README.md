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

### Component responsibilities

The runtime is deliberately split into components with narrow responsibilities:

| Component | Responsibility |
| --- | --- |
| `ProfileProvider` | Resolves a profile name into a `Profile`, including settings such as the random seed and `fail_fast` behavior. External profile sources can implement this contract without changing the orchestrator. |
| `Profile` | Carries run-level configuration into generators and validators. It is a lightweight dataclass rather than an environment or storage model. |
| `Generator` | Defines one synthetic dataset, its output name, and the datasets it depends on. Its `run` method receives the profile and read-only dependency context, and returns a `GenerationResult`. |
| `DependencyGraph` | Validates generator declarations and calculates a dependency-safe execution order. Generators do not need to know their position in the pipeline. |
| `Orchestrator` | Runs generators in dependency order, isolates dependency rows before passing them downstream, checks generator output names, invokes validators, and builds the run manifest. |
| `DatasetValidator` | Checks a generated dataset and returns a `ValidationResult`. The current built-in validator is `NonEmptyValidator`; additional validators can be injected per dataset through the orchestrator constructor. |
| `ValidationResult` | Records whether a check passed, its message, validator name, and severity. An error-severity failure blocks the run; a warning is recorded and allows the run to continue. |
| `RunManifest` | Collects generation and validation results, converts them to JSON-compatible data, and writes the manifest to disk. |
| `GenerationApplication` | Coordinates profile lookup, orchestration, and publishing. This keeps composition outside the core orchestration logic. |
| `GenerationResultPublisher` | Defines the output boundary. `JsonManifestPublisher` writes the manifest locally; `UnityCatalogPublisher` writes generated datasets to Unity Catalog tables. |
| `cli.py` | Parses command-line and environment configuration, creates the default generators and publishers, configures logging, and translates outcomes into process exit codes. |

The runtime sequence is:

```text
CLI configuration
  |
  v
ProfileProvider -> Profile
  |
  v
Orchestrator -> DependencyGraph -> Generators
  |                              |
  |                              v
  |                       GenerationResult
  v
DatasetValidator -> ValidationResult
  |
  v
RunManifest -> GenerationResultPublisher
```

For each generator, the orchestrator makes dependency datasets available through
the context mapping. The generator output is copied into the manifest and then
validated. With `fail_fast=False`, all generators run and blocking validation
failures are reported at the end. With `fail_fast=True`, the orchestrator stops
after the first blocking dataset failure.

The current validation boundary is intentional: generators are responsible for
producing JSON-compatible rows, while validators check collection-level behavior
such as whether a dataset is empty. Row schemas and field-level types can be
introduced by generator implementations when the external data contract is
stable.

## Setup

Create or activate a Python 3.10+ environment, then install the package and its
development tools:

```powershell
python -m pip install -e ".[dev]"
```

The editable install provides the `sdg-run` command and installs pytest. The
commands below assume the repository root is the current directory.

## Run

Run the installed command with defaults. It writes `manifest.json` in the
repository root:

```powershell
sdg-run
```

To run directly from a source checkout without installing the package, set
`PYTHONPATH` for the current PowerShell session and invoke the module or wrapper:

```powershell
$env:PYTHONPATH = "src"
python -m sdg.cli
# or
python .\scripts\run_local.py
```

The CLI exits with `0` on success, `3` when validation blocks the run, and `1`
for other runtime failures. The JSON publisher does not require PySpark.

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

Run `sdg-run` from a Databricks or PySpark runtime configured to access the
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

Run the complete suite:

```powershell
python -m pytest tests -q
```

The test configuration in `pyproject.toml` also supports `python -m pytest`.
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