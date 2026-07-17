"""Pipeline from Stage-1 folder analysis to canonical document boundaries."""

from __future__ import annotations

import argparse
from pathlib import Path

from actions.build_stage1_document_boundaries import (
    build_stage1_document_boundaries,
)


PIPELINE_ID = "FOLDER_ANALYSIS_TO_DOCUMENT_BOUNDARIES"


def run_folder_analysis_to_document_boundaries(
    target_folder: Path,
    *,
    folder_analysis_path: Path | None = None,
    output_path: Path | None = None,
) -> dict[str, object]:
    """Convert folder_analysis_result.json to document_boundaries.json."""
    return build_stage1_document_boundaries(
        target_folder,
        folder_analysis_path=folder_analysis_path,
        output_path=output_path,
    )


def parse_arguments() -> argparse.Namespace:
    """Parse command-line arguments."""
    parser = argparse.ArgumentParser(
        description="Run FOLDER_ANALYSIS_TO_DOCUMENT_BOUNDARIES."
    )
    parser.add_argument("target_folder", type=Path)
    parser.add_argument("--folder-analysis", type=Path, default=None)
    parser.add_argument("--output", type=Path, default=None)
    return parser.parse_args()


def main() -> int:
    """Run the pipeline CLI with safe output."""
    arguments = parse_arguments()
    print(f"pipeline ID: {PIPELINE_ID}")
    print(f"target folder: {arguments.target_folder}")

    try:
        result = run_folder_analysis_to_document_boundaries(
            arguments.target_folder,
            folder_analysis_path=arguments.folder_analysis,
            output_path=arguments.output,
        )
    except Exception as error:
        print(f"safe error: {error}")
        return 1

    print(f"suspected files received: {result['suspected_files_received']}")
    print(
        "confirmed multi-document count: "
        f"{result['confirmed_multi_document_count']}"
    )
    print(f"uncertain count: {result['uncertain_count']}")
    print(f"boundary output path: {result['output_path']}")
    print("success: folder analysis converted to document boundaries")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
