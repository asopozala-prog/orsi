"""Executable FOLDER_ISSUERS_TO_DOCUMENT_TAXONOMY pipeline."""

from __future__ import annotations

import argparse
from pathlib import Path

from actions.run_issuer_document_taxonomy import (
    run_issuer_document_taxonomy,
)


PIPELINE_ID = "FOLDER_ISSUERS_TO_DOCUMENT_TAXONOMY"


def run_folder_issuers_to_document_taxonomy(
    target_folder: Path,
    *,
    folder_analysis_path: Path | None = None,
    output_path: Path | None = None,
) -> dict[str, object]:
    """Run issuer taxonomy generation from Stage-1 folder issuers."""
    return run_issuer_document_taxonomy(
        target_folder,
        folder_analysis_path=folder_analysis_path,
        output_path=output_path,
    )


def parse_arguments() -> argparse.Namespace:
    """Parse command-line arguments."""
    parser = argparse.ArgumentParser(
        description="Run FOLDER_ISSUERS_TO_DOCUMENT_TAXONOMY."
    )
    parser.add_argument(
        "target_folder",
        type=Path,
        help="Target folder containing Stage-1 folder analysis.",
    )
    parser.add_argument(
        "--folder-analysis",
        type=Path,
        default=None,
        help="Optional folder_analysis_result.json input path.",
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=None,
        help="Optional issuer_document_taxonomy.json output path.",
    )
    return parser.parse_args()


def main() -> int:
    """Run the pipeline CLI with safe output."""
    arguments = parse_arguments()
    print(f"pipeline: {PIPELINE_ID}")
    print(f"target folder: {arguments.target_folder}")

    try:
        summary = run_folder_issuers_to_document_taxonomy(
            arguments.target_folder,
            folder_analysis_path=arguments.folder_analysis,
            output_path=arguments.output,
        )
    except Exception as error:
        print(f"safe error: {error}")
        return 1

    print(f"issuer count: {summary['issuer_count']}")
    print(f"document type count: {summary['document_type_count']}")
    print(f"output path: {summary['output_path']}")
    print(f"AI job state path: {summary['ai_job_state_path']}")
    print(f"output changed: {summary['output_changed']}")
    print("success: pipeline complete")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
