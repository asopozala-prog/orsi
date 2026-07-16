"""Executable PAGE_EVIDENCE_TO_FOLDER_KNOWLEDGE pipeline."""

from __future__ import annotations

import argparse
from pathlib import Path

from actions.run_folder_document_analysis import (
    run_folder_document_analysis,
)


PIPELINE_ID = "PAGE_EVIDENCE_TO_FOLDER_KNOWLEDGE"


def run_page_evidence_to_folder_knowledge(
    target_folder: Path,
    *,
    evidence_path: Path | None = None,
    report_output_path: Path | None = None,
    json_output_path: Path | None = None,
) -> dict[str, object]:
    """Run folder knowledge generation from saved page evidence."""
    return run_folder_document_analysis(
        target_folder,
        evidence_path=evidence_path,
        report_output_path=report_output_path,
        json_output_path=json_output_path,
    )


def parse_arguments() -> argparse.Namespace:
    """Parse command-line arguments."""
    parser = argparse.ArgumentParser(
        description="Run PAGE_EVIDENCE_TO_FOLDER_KNOWLEDGE."
    )
    parser.add_argument(
        "target_folder",
        type=Path,
        help="Target folder containing saved page evidence.",
    )
    parser.add_argument(
        "--evidence",
        type=Path,
        default=None,
        help="Optional evidence input path.",
    )
    parser.add_argument(
        "--report-output",
        type=Path,
        default=None,
        help="Optional human report output path.",
    )
    parser.add_argument(
        "--json-output",
        type=Path,
        default=None,
        help="Optional machine JSON output path.",
    )
    return parser.parse_args()


def main() -> int:
    """Run the pipeline CLI."""
    arguments = parse_arguments()

    try:
        summary = run_page_evidence_to_folder_knowledge(
            arguments.target_folder,
            evidence_path=arguments.evidence,
            report_output_path=arguments.report_output,
            json_output_path=arguments.json_output,
        )
    except Exception as error:
        print(f"safe error: {error}")
        return 1

    print(f"pipeline: {PIPELINE_ID}")
    print(f"target folder: {summary['target_folder']}")
    print(f"evidence path: {summary['evidence_path']}")
    print(f"report output path: {summary['report_output_path']}")
    print(f"JSON output path: {summary['json_output_path']}")
    print(
        "suspected multi-document count: "
        f"{summary['suspected_multi_document_files']}"
    )
    print(f"report byte size: {summary['report_bytes']}")
    print(f"JSON byte size: {summary['json_bytes']}")
    print("success: pipeline complete")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
