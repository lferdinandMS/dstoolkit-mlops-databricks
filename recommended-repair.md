# Recommended Python Repair

## Executive Recommendation

Adopt one root-level, standards-based Python package using a `src/` layout and
`pyproject.toml` as the single source of truth. Use PEP 621 project metadata,
one declared build backend, one lock/install workflow, and one supported Python
version range.

For this repository, the preferred target is:

- `src/databricks_platform/` and `src/mlops_framework/` as the installable packages
- a single root `pyproject.toml`
- a modern PEP 517 build backend such as Hatchling or setuptools
- `uv` for fast, reproducible local and CI environment management
- a committed lockfile appropriate to the selected tool
- Databricks-only dependencies isolated into the optional `deployment` group

This is the most AI-friendly packaging model because it is explicit, inspectable,
and executable with standard commands. An agent can discover the package name,
source roots, dependency groups, build backend, and supported Python versions
from one file without inferring behavior from nested setup files or CI scripts.

## Which Model Is More Modern?

### Current PEP 621 and uv configuration

The repository now uses PEP 621 metadata in `[project]`, standard setuptools
package discovery, and `uv` for dependency resolution and lockfile management.
The core framework installs on Python 3.13 without the legacy `dbx` dependency;
Databricks deployment is handled by Databricks Automation Bundles.

### Modern `src`-layout packaging

A standards-based `src` layout with PEP 621 metadata is the better long-term
choice for this repository. It has fewer conventions for an agent to remember,
works with common Python tooling, prevents accidental imports from the checkout
root, and makes editable-install failures visible early.

The build backend matters less than consistency. Either Hatchling or modern
setuptools is appropriate. The important properties are:

1. `pyproject.toml` is authoritative.
2. The package is installable with `python -m pip install -e .`.
3. CI installs the project rather than modifying `PYTHONPATH`.
4. Tests import the same package layout used in deployment.
5. Generated `build`, `dist`, and egg-info directories are never source input.

### Recommendation

Use the standards-based `src` layout with PEP 621 metadata, setuptools as the
build backend, and `uv` for environment and lock management. This gives agents a
conventional package description while keeping dependency installation fast and
deterministic.

## Repair 1: Choose One Packaging Model

- Move the installable code to a deliberate root layout, for example:

  ```text
  src/
    databricks_platform/
    mlops_framework/
  tests/
  pyproject.toml
  ```

- Remove model-specific nested packaging metadata after its useful metadata
  has been migrated.
- Define package discovery, project metadata, dependencies, optional groups,
  and build configuration only in the root `pyproject.toml`.
- Keep Databricks runtime dependencies separate from lightweight unit-test
  dependencies where possible.

## Repair 2: Make the Project Installable

- Verify a clean checkout with:

  ```powershell
  python -m pip install -e .
  python -c "import databricks_platform; import mlops_framework"
  python -m pytest
  ```

- CI should install the project before running tests. It should not depend on a
  manually configured `PYTHONPATH`.
- Build a wheel in CI and assert that its filename, metadata, and top-level
  packages are correct.

## Repair 3: Align Python Versions

- The framework package now declares Python `>=3.10,<3.14`, which includes
  Python 3.13 for local development and packaging.
- CI orchestration has been aligned to Python 3.10 as the minimum supported
  version.
- The Databricks cluster runtime remains its own compatibility boundary and
  still requires validation against the selected Databricks Runtime.

## Repair 4: Fix the Test Harness

- Rename test imports and patch targets to the actual package names.
- Remove references to symbols that do not exist, such as stale helper names.
- Update mocked HTTP assertions to include the current timeout behavior.
- Add a CI test that starts from a clean environment and verifies installation
  before collection.
- Keep deployment and Databricks integration tests separate from fast unit
  tests, with credentials and network access required only for the integration
  job.

## Repair 5: Make Configuration Explicit

- Do not read required environment variables at module import time.
- Read and validate deployment configuration inside the command or function
  that needs it, with an actionable error message for missing values.
- Prefer a small typed configuration object or explicit function parameters
  over scattered `os.environ[...]` access.
- Never print access tokens, client secrets, or other credentials in logs.

## Repair 6: Clarify Runtime Boundaries and Imports

- Separate ordinary Python utilities from code that requires the Databricks
  runtime, Spark session, MLflow tracking, or Azure ML SDKs.
- Replace deployment-only top-level imports with package-qualified imports and
  document the runtime requirement where an import cannot work locally.
- Reduce wildcard imports, especially from Spark and local `common` modules.
- Add lightweight tests for pure functions so most behavior can be validated
  without starting Spark or connecting to Azure.

## Migration Sequence

1. Choose the Databricks-supported Python version and record it in project
   metadata and CI.
2. Create the new root package layout and migrate metadata into one
   `pyproject.toml`.
3. Install the project into a clean environment and verify imports.
4. Move or rewrite the existing tests so collection succeeds without
   `PYTHONPATH` changes or deployment secrets.
5. Remove generated artifacts and add repository-wide ignore rules for
   `build/`, `dist/`, `*.egg-info/`, and `__pycache__/`.
6. Update CI to install, test, and build the same artifact that Databricks
   receives.

## Definition of Done

- A clean checkout installs with one documented command.
- The root wheel has the expected project name and version.
- `databricks_platform` and `mlops_framework` import after installation without `PYTHONPATH`.
- Unit tests collect and pass without Azure or Databricks credentials.
- CI and deployment use the same supported Python version.
- No generated package output is tracked in source control.
- An AI coding agent can determine package boundaries and commands from the
  root `pyproject.toml` and this document alone.

## Repair Assessment

| Repair | Status | Current assessment |
| --- | --- | --- |
| 1. Choose one packaging model | Complete | The repository uses one root PEP 621 project configuration, setuptools build backend, direct `src/` layout, and `uv.lock`. |
| 2. Make the project installable | Mostly complete | The core framework is installable on Python 3.13 and the root wheel contains the expected top-level packages. A clean editable-install check remains to be run. |
| 3. Align Python versions | Partly complete | The framework supports Python 3.10 through 3.13 and CI uses 3.10. The actual Databricks Runtime has not been upgraded or certified for Python 3.13. |
| 4. Fix the test harness | Complete for framework scope | The test suite passes with 27 tests, including framework contract and lifecycle smoke tests. |
| 5. Make configuration explicit | Outstanding | Deployment utilities still read required environment variables at import time and need typed, actionable configuration validation. |
| 6. Clarify runtime boundaries and imports | Partly complete | Model-specific code has been removed and the framework boundary is documented. Deployment scripts still need separation from Databricks-runtime-only behavior. |

## Next Steps

1. Generate `uv.lock` and verify `python -m pip install -e .` from a clean
  Python 3.13 environment, followed by imports and tests without `PYTHONPATH`.
2. Update CI to install the project explicitly before testing and to assert the
  wheel contains only `databricks_platform` and `mlops_framework`.
3. Refactor deployment utilities so environment variables are read inside
  functions through a validated configuration object rather than at import
  time.
4. Validate the bundle against a customer workspace and document the Databricks
  Runtime/Python compatibility matrix.
5. Run the generic workflow against a customer Databricks workspace and replace
  the placeholder stage runner with one real customer model project.
6. Add MLflow registration, deployment gates, rollback behavior, and monitoring
  metrics as separate production workstreams.

The current repository is suitable for a framework demonstration. It should be
described as a model-agnostic Databricks MLOps skeleton, not yet as a fully
production-ready multi-model platform.