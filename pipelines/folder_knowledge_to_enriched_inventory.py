"""Executable FOLDER_KNOWLEDGE_TO_ENRICHED_INVENTORY pipeline."""

from __future__ import annotations

import argparse
from pathlib import Path

from actions.enrich_stage1_inventory import enrich_stage1_inventory


PIPELINE_ID = "FOLDER_KNOWLEDGE_TO_ENRICHED_INVENTORY"


def run_folder_knowledge_to_enriched_inventory(
    target_folder: Path,
    *,
    inventory_path: Path | None = None,
    folder_analysis_path: Path | None = None,
    report_output_path: Path | None = None,
    orsi_brain_path: Path | None = None,
) -> dict[str, object]:
    """Run Stage-1 inventory enrichment from folder knowledge."""
    return enrich_stage1_inventory(
        target_folder,
        inventory_path=inventory_path,
        folder_analysis_path=folder_analysis_path,
        report_output_path=report_output_path,
        orsi_brain_path=orsi_brain_path,
    )


def parse_arguments() -> argparse.Namespace:
    """Parse command-line arguments."""
    parser = argparse.ArgumentParser(
        description="Run FOLDER_KNOWLEDGE_TO_ENRICHED_INVENTORY."
    )
    parser.add_argument(
        "target_folder",
        type=Path,
        help="Target folder containing Stage-1 folder knowledge.",
    )
    parser.add_argument(
        "--inventory",
        type=Path,
        default=None,
        help="Optional inventory CSV path.",
    )
    parser.add_argument(
        "--folder-analysis",
        type=Path,
        default=None,
        help="Optional folder_analysis_result.json path.",
    )
    parser.add_argument(
        "--report-output",
        type=Path,
        default=None,
        help="Optional folder_report.txt output path.",
    )
    parser.add_argument(
        "--orsi-brain",
        type=Path,
        default=None,
        help="Optional Orsi Brain path containing the Document Library.",
    )
    return parser.parse_args()


def main() -> int:
    """Run the pipeline CLI."""
    arguments = parse_arguments()

    try:
        summary = run_folder_knowledge_to_enriched_inventory(
            arguments.target_folder,
            inventory_path=arguments.inventory,
            folder_analysis_path=arguments.folder_analysis,
            report_output_path=arguments.report_output,
            orsi_brain_path=arguments.orsi_brain,
        )
    except Exception as error:
        print(f"safe error: {error}")
        return 1

    print(f"pipeline: {PIPELINE_ID}")
    print(f"target folder: {summary['target_folder']}")
    print(f"inventory path: {summary['inventory_path']}")
    print(f"folder report path: {summary['report_output_path']}")
    print(f"files enriched: {summary['rows_enriched']}")
    print(f"unknown files: {summary['unknown_files']}")
    print("success: pipeline complete")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
