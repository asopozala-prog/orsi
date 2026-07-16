"""Executable PDF_FOLDER_TO_PAGE_EVIDENCE pipeline."""

from __future__ import annotations

import argparse
from pathlib import Path

from actions.build_folder_pdf_evidence_report import (
    build_folder_pdf_evidence_report,
)


PIPELINE_ID = "PDF_FOLDER_TO_PAGE_EVIDENCE"


def run_pdf_folder_to_page_evidence(
    target_folder: Path,
    *,
    output_path: Path | None = None,
) -> dict[str, object]:
    """Run PDF folder evidence generation."""
    return build_folder_pdf_evidence_report(
        target_folder,
        output_path=output_path,
    )


def parse_arguments() -> argparse.Namespace:
    """Parse command-line arguments."""
    parser = argparse.ArgumentParser(
        description="Run PDF_FOLDER_TO_PAGE_EVIDENCE."
    )
    parser.add_argument(
        "target_folder",
        type=Path,
        help="Target folder containing PDFs.",
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=None,
        help="Optional evidence output path.",
    )
    return parser.parse_args()


def main() -> int:
    """Run the pipeline CLI."""
    arguments = parse_arguments()

    try:
        summary = run_pdf_folder_to_page_evidence(
            arguments.target_folder,
            output_path=arguments.output,
        )
    except Exception as error:
        print(f"safe error: {error}")
        return 1

    print(f"pipeline: {PIPELINE_ID}")
    print(f"target folder: {summary['target_folder']}")
    print(f"output path: {summary['output_path']}")
    print(f"PDF count: {summary['pdf_count']}")
    print(f"page count: {summary['page_count']}")
    print(f"output byte size: {summary['output_bytes']}")
    print("success: pipeline complete")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
