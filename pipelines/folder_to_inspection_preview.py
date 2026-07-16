"""Executable FOLDER_TO_INSPECTION_PREVIEW pipeline."""

from __future__ import annotations

import argparse
from pathlib import Path

from actions.inspect_folder_preview import inspect_folder_preview


PIPELINE_ID = "FOLDER_TO_INSPECTION_PREVIEW"


def run_folder_to_inspection_preview(
    target_folder: Path,
) -> dict[str, object]:
    """Run folder preview and create _orsi/folder_tree.txt."""
    return inspect_folder_preview(target_folder)


def parse_arguments() -> argparse.Namespace:
    """Parse command-line arguments."""
    parser = argparse.ArgumentParser(
        description="Run FOLDER_TO_INSPECTION_PREVIEW."
    )
    parser.add_argument(
        "target_folder",
        type=Path,
        help="Target folder to preview.",
    )
    return parser.parse_args()


def main() -> int:
    """Run the pipeline CLI."""
    arguments = parse_arguments()

    try:
        summary = run_folder_to_inspection_preview(arguments.target_folder)
    except Exception as error:
        print(f"safe error: {error}")
        return 1

    print(f"pipeline: {PIPELINE_ID}")
    print(f"target folder: {summary['target_folder']}")
    print(f"files found: {summary['files_found']}")
    print(f"folders found: {summary['folders_found']}")
    print(f"estimated seconds: {summary['estimated_seconds']}")
    print(f"PDF count: {summary['pdf_count']}")
    print(f"page count: {summary['total_pdf_pages']}")
    print(
        "boundary candidate count: "
        f"{summary['boundary_candidate_count']}"
    )
    print(f"folder tree path: {summary['folder_tree_path']}")
    print("success: pipeline complete")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
