"""Pipeline from confirmed document boundaries to split PDFs."""

from __future__ import annotations

import argparse
from pathlib import Path

from actions.split_confirmed_document_boundaries import (
    split_confirmed_document_boundaries,
)


PIPELINE_ID = "DOCUMENT_BOUNDARIES_TO_SPLIT_DOCUMENTS"


def run_document_boundaries_to_split_documents(
    target_folder: Path,
    *,
    boundaries_path: Path | None = None,
) -> dict[str, object]:
    """Split confirmed multi-document PDFs into logical split PDFs."""
    return split_confirmed_document_boundaries(
        target_folder,
        boundaries_path=boundaries_path,
    )


def parse_arguments() -> argparse.Namespace:
    """Parse command-line arguments."""
    parser = argparse.ArgumentParser(
        description="Split confirmed document boundaries into logical PDFs.",
    )
    parser.add_argument("target_folder", type=Path)
    parser.add_argument("--boundaries", type=Path, default=None)
    return parser.parse_args()


def main() -> int:
    """Run the pipeline CLI with safe output."""
    args = parse_arguments()
    print(f"pipeline ID: {PIPELINE_ID}")
    print(f"target folder: {args.target_folder}")

    try:
        result = run_document_boundaries_to_split_documents(
            args.target_folder,
            boundaries_path=args.boundaries,
        )
    except Exception as error:
        print(f"safe error: {error}")
        return 1

    print(f"confirmed source count: {result['confirmed_sources']}")
    print(f"sources split: {result['sources_split']}")
    print(f"split files created: {result['split_files_created']}")
    print(f"split files reused: {result['split_files_reused']}")
    print(f"single-document skipped: {result['single_document_skipped']}")
    print(f"uncertain skipped: {result['uncertain_skipped']}")
    print(f"inventory rows: {result['inventory_rows']}")
    print(f"inventory path: {result['inventory_path']}")
    print(f"inventory changed: {result['inventory_changed']}")
    if result["backup_path"]:
        print(f"backup path: {result['backup_path']}")
    print("success: document boundaries split")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
