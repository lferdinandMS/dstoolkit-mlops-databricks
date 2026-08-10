import argparse
from collections.abc import Sequence
import logging
import os
from pathlib import Path
from typing import Any

from sdg.application import GenerationApplication
from sdg.contracts.generation_result_publisher import GenerationResultPublisher
from sdg.contracts.profile_provider import ProfileProvider
from sdg.generators.openbanking_stub import OpenBankingBalanceGeneratorStub
from sdg.generators.providerbalance_stub import ProviderBalanceGeneratorStub
from sdg.generators.pspgenerator_stub import PSPGeneratorStub
from sdg.generators.transaction_stub import TransactionGenerator
from sdg.orchestrator import Orchestrator, ValidationFailedError
from sdg.profile_providers import NamedProfileProvider
from sdg.publishers import (
    CompositePublisher,
    JsonManifestPublisher,
    SparkTableWriter,
    UnityCatalogPublisher,
)


logger = logging.getLogger(__name__)

SUCCESS_EXIT_CODE = 0
RUNTIME_FAILURE_EXIT_CODE = 1
VALIDATION_FAILURE_EXIT_CODE = 3


def parse_args(argv: Sequence[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Generate synthetic payment data.")
    parser.add_argument(
        "--profile",
        default=os.getenv("SDG_PROFILE", "stable_growth"),
        help="Profile name (environment: SDG_PROFILE).",
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=Path(os.getenv("SDG_OUTPUT", "manifest.json")),
        help="JSON manifest destination (environment: SDG_OUTPUT).",
    )
    parser.add_argument(
        "--publisher",
        choices=("json", "unity-catalog"),
        default=os.getenv("SDG_PUBLISHER", "json"),
        help="Output destination (environment: SDG_PUBLISHER).",
    )
    parser.add_argument(
        "--catalog",
        default=os.getenv("SDG_CATALOG"),
        help="Unity Catalog catalog (environment: SDG_CATALOG).",
    )
    parser.add_argument(
        "--schema",
        default=os.getenv("SDG_SCHEMA"),
        help="Unity Catalog schema (environment: SDG_SCHEMA).",
    )
    parser.add_argument(
        "--write-mode",
        choices=("append", "error", "errorifexists", "ignore", "overwrite"),
        default=os.getenv("SDG_WRITE_MODE", "overwrite"),
        help="Unity Catalog table write mode (environment: SDG_WRITE_MODE).",
    )
    parser.add_argument(
        "--log-level",
        choices=("DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"),
        default=os.getenv("SDG_LOG_LEVEL", "INFO").upper(),
        help="Logging threshold (environment: SDG_LOG_LEVEL).",
    )
    args = parser.parse_args(argv)
    if args.publisher == "unity-catalog":
        if not args.catalog:
            parser.error("--catalog is required for the unity-catalog publisher")
        if not args.schema:
            parser.error("--schema is required for the unity-catalog publisher")
    else:
        if args.catalog:
            parser.error("--catalog is only valid when --publisher unity-catalog")
        if args.schema:
            parser.error("--schema is only valid when --publisher unity-catalog")
        if args.write_mode != "overwrite":
            parser.error("--write-mode is only valid when --publisher unity-catalog")
    return args


def _get_spark_session() -> Any:
    try:
        from pyspark.sql import SparkSession
    except ImportError as error:
        raise RuntimeError(
            "The unity-catalog publisher requires a Databricks or PySpark runtime"
        ) from error

    return SparkSession.getActiveSession() or SparkSession.builder.getOrCreate()


def create_publisher(args: argparse.Namespace) -> GenerationResultPublisher:
    if args.publisher == "json":
        return JsonManifestPublisher(args.output)

    return CompositePublisher(
        [
            JsonManifestPublisher(args.output),
            UnityCatalogPublisher(
                writer=SparkTableWriter(_get_spark_session()),
                catalog=args.catalog,
                schema=args.schema,
                mode=args.write_mode,
            ),
        ]
    )


def main(
    argv: Sequence[str] | None = None,
    *,
    profile_provider: ProfileProvider | None = None,
    publisher: GenerationResultPublisher | None = None,
) -> int:
    args = parse_args(argv)
    logging.basicConfig(
        level=getattr(logging, args.log_level),
        format="%(asctime)s %(levelname)s %(name)s %(message)s",
    )

    generators = [
        OpenBankingBalanceGeneratorStub(),
        ProviderBalanceGeneratorStub(),
        PSPGeneratorStub(),
        TransactionGenerator(),
    ]
    application = GenerationApplication(
        profile_provider=profile_provider or NamedProfileProvider(),
        orchestrator=Orchestrator(generators),
        publisher=publisher or create_publisher(args),
    )
    try:
        application.run(args.profile)
    except ValidationFailedError as error:
        logger.error("orchestration_failed reason=validation detail=%s", error)
        return VALIDATION_FAILURE_EXIT_CODE
    except Exception as error:
        logger.error("orchestration_failed reason=runtime detail=%s", error)
        return RUNTIME_FAILURE_EXIT_CODE

    logger.info("publication_completed publisher=%s", args.publisher)
    logger.info("orchestration_pass")
    return SUCCESS_EXIT_CODE


if __name__ == "__main__":
    raise SystemExit(main())