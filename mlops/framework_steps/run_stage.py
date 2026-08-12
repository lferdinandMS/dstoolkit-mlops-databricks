"""Generic Databricks workflow stage runner for the framework demonstration."""

import argparse

from mlops_framework.runner import VALID_STAGES, run_stage


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--stage", required=True, choices=sorted(VALID_STAGES))
    parser.add_argument("--project-config", required=True)
    args = parser.parse_args()
    run_stage(args.stage, args.project_config)


if __name__ == "__main__":
    main()
