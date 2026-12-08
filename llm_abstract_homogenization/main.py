"""Command line interface: ``theses collect``, ``theses preprocess``, ``theses embed`` and ``theses manifest``."""

import argparse
import logging
import sys
from collections.abc import Sequence
from pathlib import Path

from llm_abstract_homogenization.collect.client import FetchError, PoliteClient, create_http_client
from llm_abstract_homogenization.collect.harvest import HarvestError, collect
from llm_abstract_homogenization.preprocess.pipeline import DEFAULT_REPORTS_DIR, STEPS, PipelineError, preprocess


def _run_collect(args: argparse.Namespace) -> None:
    with create_http_client() as http_client:
        collect(PoliteClient(http_client), args.data_dir / "raw", fresh=args.fresh)


def _run_embed(args: argparse.Namespace) -> None:
    from llm_abstract_homogenization.embeddings import embed

    embed(args.data_dir)


def _run_manifest(args: argparse.Namespace) -> None:
    from llm_abstract_homogenization.manifest import write_manifest

    write_manifest(args.data_dir)


def _parse_years(text: str) -> range:
    first, _, last = text.partition("-")
    try:
        years = range(int(first), int(last or first) + 1)
    except ValueError:
        years = range(0)
    if not years:
        raise argparse.ArgumentTypeError(f"expected YEAR or FIRST-LAST, got {text!r}")
    return years


def _run_preprocess(args: argparse.Namespace) -> None:
    preprocess(args.data_dir, args.years, args.reports_dir, from_step=args.from_step)


def build_parser() -> argparse.ArgumentParser:
    """Describe the command line arguments."""
    common = argparse.ArgumentParser(add_help=False)
    common.add_argument("--data-dir", type=Path, default=Path("data"), help="data directory (default: ./data)")

    parser = argparse.ArgumentParser(prog="theses", description="Dataset of CTU thesis abstracts.")
    commands = parser.add_subparsers(dest="command", required=True)

    collect_parser = commands.add_parser("collect", parents=[common], help="download raw metadata from CTU DSpace")
    collect_parser.add_argument("--fresh", action="store_true", help="delete the previous download and start over")
    collect_parser.set_defaults(run=_run_collect)

    preprocess_parser = commands.add_parser("preprocess", parents=[common], help="build the table from the raw data")
    preprocess_parser.add_argument(
        "--years", type=_parse_years, default=range(2019, 2027), help="years of issue (default: 2019-2026)"
    )
    preprocess_parser.add_argument(
        "--from-step", choices=list(STEPS), help="rerun this step and all after it, reusing the earlier results"
    )
    preprocess_parser.add_argument(
        "--reports-dir",
        type=Path,
        default=DEFAULT_REPORTS_DIR,
        help=f"where to write the reports (default: {DEFAULT_REPORTS_DIR})",
    )
    preprocess_parser.set_defaults(run=_run_preprocess)

    embed_parser = commands.add_parser("embed", parents=[common], help="LSA embeddings and the input for SPECTER2")
    embed_parser.set_defaults(run=_run_embed)

    manifest_parser = commands.add_parser("manifest", parents=[common], help="checksums of the finished dataset")
    manifest_parser.set_defaults(run=_run_manifest)
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    """Run the command line interface.

    Args:
        argv: Arguments without the program name; ``sys.argv`` when omitted.

    Returns:
        Process exit code.
    """
    args = build_parser().parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s", datefmt="%H:%M:%S")
    logging.getLogger("httpx").setLevel(logging.WARNING)
    try:
        args.run(args)
    except (FetchError, HarvestError, PipelineError) as error:
        print(f"Error: {error}", file=sys.stderr)
        return 1
    except KeyboardInterrupt:
        print("Interrupted; run the command again to continue.", file=sys.stderr)
        return 130
    return 0


if __name__ == "__main__":
    sys.exit(main())
