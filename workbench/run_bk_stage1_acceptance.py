"""Temporary acceptance orchestrator for the permanent Stage-1 pipelines."""

from __future__ import annotations

import argparse
import csv
import json
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

from actions.format_folder_analysis_report import format_folder_analysis_report
from pipelines.document_boundaries_to_split_documents import (
    PIPELINE_ID as SPLIT_DOCUMENTS_PIPELINE_ID,
    run_document_boundaries_to_split_documents,
)
from pipelines.folder_analysis_to_document_boundaries import (
    PIPELINE_ID as BOUNDARY_PIPELINE_ID,
    run_folder_analysis_to_document_boundaries,
)
from pipelines.folder_issuers_to_document_taxonomy import (
    PIPELINE_ID as TAXONOMY_PIPELINE_ID,
    run_folder_issuers_to_document_taxonomy,
)
from pipelines.folder_to_initial_inventory import (
    PIPELINE_ID as INVENTORY_PIPELINE_ID,
    run_folder_to_initial_inventory,
)
from pipelines.folder_to_inspection_preview import (
    PIPELINE_ID as PREVIEW_PIPELINE_ID,
    run_folder_to_inspection_preview,
)
from pipelines.folder_knowledge_to_enriched_inventory import (
    PIPELINE_ID as ENRICHED_INVENTORY_PIPELINE_ID,
    run_folder_knowledge_to_enriched_inventory,
)
from pipelines.page_evidence_to_folder_knowledge import (
    PIPELINE_ID as KNOWLEDGE_PIPELINE_ID,
    run_page_evidence_to_folder_knowledge,
)
from pipelines.pdf_folder_to_page_evidence import (
    PIPELINE_ID as EVIDENCE_PIPELINE_ID,
    run_pdf_folder_to_page_evidence,
)
from shared.ai import default_managed_folder_ai_job_path


DEFAULT_TARGET_FOLDER = Path(
    "/Users/kugel/Documents/Orsi-File-Steward/BK_Bank"
)
ENRICHED_INVENTORY_COLUMNS = {
    "issuer",
    "document_type",
    "canonical_document_type",
    "extraction_status",
    "last_inspected_at",
}


@dataclass(frozen=True)
class Stage:
    """One Stage-1 pipeline and its required output artifact."""

    number: int
    pipeline_name: str
    required_output: Callable[[Path], Path]
    runner: Callable[[Path], dict[str, object]]


def folder_tree_path(target_folder: Path) -> Path:
    """Return the Stage-1 folder preview artifact path."""
    return target_folder / "_orsi" / "folder_tree.txt"


def inventory_path(target_folder: Path) -> Path:
    """Return the Stage-2 initial inventory artifact path."""
    return target_folder / "_orsi" / "inventory.csv"


def page_evidence_path(target_folder: Path) -> Path:
    """Return the Stage-3 page evidence artifact path."""
    return (
        target_folder
        / "_orsi"
        / "folder_knowledge"
        / "pdf_page_evidence.txt"
    )


def folder_report_path(target_folder: Path) -> Path:
    """Return the Stage-4 human folder report artifact path."""
    return target_folder / "_orsi" / "folder_report.txt"


def folder_analysis_json_path(target_folder: Path) -> Path:
    """Return the Stage-4 machine folder-analysis artifact path."""
    return (
        target_folder
        / "_orsi"
        / "folder_knowledge"
        / "folder_analysis_result.json"
    )


def document_boundaries_path(target_folder: Path) -> Path:
    """Return the Stage-7 canonical boundary output path."""
    return (
        target_folder
        / "_orsi"
        / "folder_knowledge"
        / "document_boundaries.json"
    )


def issuer_document_taxonomy_path(target_folder: Path) -> Path:
    """Return the Stage-5 issuer document taxonomy artifact path."""
    return (
        target_folder
        / "_orsi"
        / "folder_knowledge"
        / "issuer_document_taxonomy.json"
    )


def split_inventory_path(target_folder: Path) -> Path:
    """Return the Stage-8 split inventory path."""
    return target_folder / "split_documents" / "inventory.csv"


def format_final_report(target_folder: Path) -> dict[str, object]:
    """Regenerate the final Stage-1 human report."""
    return format_folder_analysis_report(target_folder)


def require_existing_artifact(path: Path, stage_number: int) -> None:
    """Stop safely when a required resume artifact is missing."""
    if not path.exists():
        raise FileNotFoundError(
            f"cannot resume: stage {stage_number} output is missing: {path}"
        )

    if not path.is_file():
        raise FileNotFoundError(
            f"cannot resume: stage {stage_number} output is not a file: {path}"
        )


def confirmed_boundary_count(path: Path) -> int:
    """Return confirmed multi-document result count from boundary JSON."""
    value = json.loads(path.read_text(encoding="utf-8"))

    if not isinstance(value, dict):
        raise ValueError(f"boundary file is not a JSON object: {path}")

    results = value.get("results")

    if not isinstance(results, list):
        raise ValueError(f"boundary file lacks results list: {path}")

    return sum(
        1
        for item in results
        if isinstance(item, dict)
        and item.get("boundary_result") == "confirmed_multi_document"
    )


def verify_enriched_inventory(path: Path, stage_number: int) -> None:
    """Verify the inventory has canonical Stage-1 enrichment columns."""
    require_existing_artifact(path, stage_number)

    with path.open("r", encoding="utf-8", newline="") as input_file:
        reader = csv.reader(input_file)
        header = next(reader, [])

    missing_columns = sorted(ENRICHED_INVENTORY_COLUMNS.difference(header))

    if missing_columns:
        raise ValueError(
            "cannot resume: stage 5 enriched inventory is missing columns: "
            + ", ".join(missing_columns)
        )


def verify_stage_output(stage_number: int, target_folder: Path) -> None:
    """Verify required output for one completed stage."""
    if stage_number == 1:
        require_existing_artifact(folder_tree_path(target_folder), stage_number)
        return

    if stage_number == 2:
        require_existing_artifact(inventory_path(target_folder), stage_number)
        return

    if stage_number == 3:
        require_existing_artifact(page_evidence_path(target_folder), stage_number)
        return

    if stage_number == 4:
        require_existing_artifact(
            folder_analysis_json_path(target_folder),
            stage_number,
        )
        return

    if stage_number == 5:
        require_existing_artifact(
            issuer_document_taxonomy_path(target_folder),
            stage_number,
        )
        return

    if stage_number == 6:
        verify_enriched_inventory(inventory_path(target_folder), stage_number)
        require_existing_artifact(folder_report_path(target_folder), stage_number)
        return

    if stage_number == 7:
        require_existing_artifact(document_boundaries_path(target_folder), stage_number)
        return

    if stage_number == 8:
        boundaries = document_boundaries_path(target_folder)
        require_existing_artifact(boundaries, stage_number)

        if confirmed_boundary_count(boundaries) > 0:
            require_existing_artifact(split_inventory_path(target_folder), stage_number)

        return

    if stage_number == 9:
        require_existing_artifact(folder_report_path(target_folder), stage_number)
        return

    raise ValueError(f"unknown stage: {stage_number}")


def print_stage_header(stage_number: int, pipeline_name: str) -> None:
    """Print a safe stage banner."""
    print("----------------------------------------")
    print(f"Stage {stage_number}")
    print(pipeline_name)
    print("----------------------------------------")


def print_safe_stage_summary(
    *,
    stage_number: int,
    target_folder: Path,
    summary: dict[str, object],
) -> None:
    """Print only safe artifact paths and counts."""
    if stage_number == 1:
        print("success")
        print(f"main output path: {summary.get('folder_tree_path')}")
        print(f"files found: {summary.get('files_found')}")
        print(f"PDF count: {summary.get('pdf_count')}")
        return

    if stage_number == 2:
        print("success")
        print(f"main output path: {summary.get('inventory_path')}")
        print(f"files indexed: {summary.get('files_indexed')}")
        print(f"PDF count: {summary.get('pdf_count')}")
        return

    if stage_number == 3:
        print("success")
        print(f"main output path: {summary.get('output_path')}")
        print(f"PDF count: {summary.get('pdf_count')}")
        print(f"page count: {summary.get('page_count')}")
        return

    if stage_number == 4:
        print("success")
        print(f"main output path: {summary.get('json_output_path')}")
        print(
            "suspected multi-document files: "
            f"{summary.get('suspected_multi_document_files')}"
        )
        return

    if stage_number == 5:
        print("success")
        print(f"main output path: {summary.get('output_path')}")
        print(f"issuer count: {summary.get('issuer_count')}")
        print(f"document type count: {summary.get('document_type_count')}")
        print(f"output changed: {summary.get('output_changed')}")
        return

    if stage_number == 6:
        print("success")
        print(f"main output path: {summary.get('report_output_path')}")
        print(f"files enriched: {summary.get('rows_enriched')}")
        print(f"unknown files: {summary.get('unknown_files')}")
        return

    if stage_number == 7:
        print("success")
        print(f"main output path: {summary.get('output_path')}")
        print(
            "confirmed multi-document count: "
            f"{summary.get('confirmed_multi_document_count')}"
        )
        print(f"uncertain count: {summary.get('uncertain_count')}")
        return

    if stage_number == 8:
        print("success")
        print(f"main output path: {summary.get('inventory_path')}")
        print(f"sources split: {summary.get('sources_split')}")
        print(f"split files created: {summary.get('split_files_created')}")
        print(f"split files reused: {summary.get('split_files_reused')}")
        return

    if stage_number == 9:
        print("success")
        print(f"main output path: {summary.get('report_output_path')}")
        print(f"report byte size: {summary.get('report_bytes')}")


def stage_definitions() -> list[Stage]:
    """Return the fixed permanent Stage-1 acceptance flow."""
    return [
        Stage(
            number=1,
            pipeline_name=PREVIEW_PIPELINE_ID,
            required_output=folder_tree_path,
            runner=run_folder_to_inspection_preview,
        ),
        Stage(
            number=2,
            pipeline_name=INVENTORY_PIPELINE_ID,
            required_output=inventory_path,
            runner=run_folder_to_initial_inventory,
        ),
        Stage(
            number=3,
            pipeline_name=EVIDENCE_PIPELINE_ID,
            required_output=page_evidence_path,
            runner=run_pdf_folder_to_page_evidence,
        ),
        Stage(
            number=4,
            pipeline_name=KNOWLEDGE_PIPELINE_ID,
            required_output=folder_analysis_json_path,
            runner=run_page_evidence_to_folder_knowledge,
        ),
        Stage(
            number=5,
            pipeline_name=TAXONOMY_PIPELINE_ID,
            required_output=issuer_document_taxonomy_path,
            runner=run_folder_issuers_to_document_taxonomy,
        ),
        Stage(
            number=6,
            pipeline_name=ENRICHED_INVENTORY_PIPELINE_ID,
            required_output=inventory_path,
            runner=run_folder_knowledge_to_enriched_inventory,
        ),
        Stage(
            number=7,
            pipeline_name=BOUNDARY_PIPELINE_ID,
            required_output=document_boundaries_path,
            runner=run_folder_analysis_to_document_boundaries,
        ),
        Stage(
            number=8,
            pipeline_name=SPLIT_DOCUMENTS_PIPELINE_ID,
            required_output=split_inventory_path,
            runner=run_document_boundaries_to_split_documents,
        ),
        Stage(
            number=9,
            pipeline_name="FORMAT_STAGE1_FOLDER_REPORT",
            required_output=folder_report_path,
            runner=format_final_report,
        ),
    ]


def run_stage1_acceptance(
    *,
    target_folder: Path,
    resume_from_stage: int,
) -> int:
    """Run the Stage-1 acceptance flow with resume checks."""
    target = target_folder.expanduser().resolve()
    stages = stage_definitions()

    for stage in stages:
        if stage.number >= resume_from_stage:
            continue

        verify_stage_output(stage.number, target)
        print(
            f"skipped stage {stage.number}: existing artifact verified"
        )

    for stage in stages:
        if stage.number < resume_from_stage:
            continue

        print_stage_header(stage.number, stage.pipeline_name)
        summary = stage.runner(target)
        verify_stage_output(stage.number, target)
        print_safe_stage_summary(
            stage_number=stage.number,
            target_folder=target,
            summary=summary,
        )

    print("Stage 1 completed successfully.")
    print(f"Inventory path: {inventory_path(target)}")
    print(f"Folder report path: {folder_report_path(target)}")
    print(
        "Folder analysis AI job state path: "
        f"{default_managed_folder_ai_job_path(target, 'folder_analysis')}"
    )
    print(
        "Issuer taxonomy AI job state path: "
        f"{default_managed_folder_ai_job_path(target, 'issuer_document_taxonomy')}"
    )
    return 0


def parse_arguments() -> argparse.Namespace:
    """Parse command-line arguments."""
    parser = argparse.ArgumentParser(
        description=(
            "Run the BK Stage-1 acceptance flow using permanent pipelines."
        )
    )
    parser.add_argument(
        "--target-folder",
        type=Path,
        default=DEFAULT_TARGET_FOLDER,
        help=(
            "Target folder to process. Defaults to the local BK_Bank test folder."
        ),
    )
    parser.add_argument(
        "--resume-from-stage",
        type=int,
        choices=(1, 2, 3, 4, 5, 6, 7, 8, 9),
        default=1,
        help=(
            "Resume from Stage 1 through 9 after verifying earlier outputs."
        ),
    )
    return parser.parse_args()


def main() -> int:
    """Run the workbench acceptance orchestrator."""
    arguments = parse_arguments()

    try:
        return run_stage1_acceptance(
            target_folder=arguments.target_folder,
            resume_from_stage=arguments.resume_from_stage,
        )
    except Exception as error:
        print("safe error:")
        print(error)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
