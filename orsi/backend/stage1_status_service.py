"""Artifact-based Stage-1 status inspection for the Orsi backend."""

from __future__ import annotations

import csv
import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any


ENRICHED_INVENTORY_COLUMNS = {
    "issuer",
    "document_type",
    "canonical_document_type",
    "extraction_status",
    "last_inspected_at",
}


@dataclass(frozen=True)
class StageDefinition:
    """One backend-visible Stage-1 step."""

    stage_number: int
    pipeline_id: str
    required_artifact_names: tuple[str, ...]


STAGE_DEFINITIONS = [
    StageDefinition(
        1,
        "FOLDER_TO_INSPECTION_PREVIEW",
        ("folder_tree",),
    ),
    StageDefinition(
        2,
        "FOLDER_TO_INITIAL_INVENTORY",
        ("inventory",),
    ),
    StageDefinition(
        3,
        "PDF_FOLDER_TO_PAGE_EVIDENCE",
        ("pdf_page_evidence",),
    ),
    StageDefinition(
        4,
        "PAGE_EVIDENCE_TO_FOLDER_KNOWLEDGE",
        ("folder_analysis_result",),
    ),
    StageDefinition(
        5,
        "FOLDER_ISSUERS_TO_DOCUMENT_TAXONOMY",
        ("issuer_document_taxonomy",),
    ),
    StageDefinition(
        6,
        "FOLDER_KNOWLEDGE_TO_ENRICHED_INVENTORY",
        ("inventory",),
    ),
    StageDefinition(
        7,
        "FOLDER_ANALYSIS_TO_DOCUMENT_BOUNDARIES",
        ("document_boundaries",),
    ),
    StageDefinition(
        8,
        "DOCUMENT_BOUNDARIES_TO_SPLIT_DOCUMENTS",
        ("document_boundaries", "split_inventory"),
    ),
    StageDefinition(
        9,
        "FORMAT_STAGE1_FOLDER_REPORT",
        ("folder_report",),
    ),
]


def resolve_target_folder(target_folder: Path) -> Path:
    """Return a resolved existing target folder."""
    target = target_folder.expanduser().resolve()

    if not target.exists():
        raise FileNotFoundError(f"Target folder does not exist: {target}")

    if not target.is_dir():
        raise NotADirectoryError(f"Target path is not a directory: {target}")

    return target


def artifact_paths(target: Path) -> dict[str, Path]:
    """Return current Stage-1 artifact paths."""
    folder_knowledge = target / "_orsi" / "folder_knowledge"
    return {
        "folder_tree": target / "_orsi" / "folder_tree.txt",
        "inventory": target / "_orsi" / "inventory.csv",
        "pdf_page_evidence": folder_knowledge / "pdf_page_evidence.txt",
        "folder_analysis_result": folder_knowledge / "folder_analysis_result.json",
        "issuer_document_taxonomy": folder_knowledge / "issuer_document_taxonomy.json",
        "document_boundaries": folder_knowledge / "document_boundaries.json",
        "split_inventory": target / "split_documents" / "inventory.csv",
        "folder_report": target / "_orsi" / "folder_report.txt",
    }


def path_complete(path: Path) -> bool:
    """Return whether one required file artifact exists."""
    return path.exists() and path.is_file()


def inventory_has_enrichment_columns(path: Path) -> tuple[bool, str]:
    """Return whether inventory.csv has Stage-1 enrichment columns."""
    if not path_complete(path):
        return False, f"Missing inventory: {path}"

    try:
        with path.open("r", encoding="utf-8", newline="") as input_file:
            reader = csv.reader(input_file)
            header = next(reader, [])
    except OSError as error:
        return False, f"Could not read inventory: {error}"

    missing = sorted(ENRICHED_INVENTORY_COLUMNS.difference(header))

    if missing:
        return False, "Inventory is missing enrichment columns: " + ", ".join(missing)

    return True, ""


def confirmed_boundary_count(path: Path) -> tuple[int, str]:
    """Count confirmed multi-document boundary results safely."""
    if not path_complete(path):
        return 0, f"Missing document boundaries: {path}"

    try:
        value = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as error:
        return 0, f"document_boundaries.json is not valid JSON: {error}"
    except OSError as error:
        return 0, f"Could not read document_boundaries.json: {error}"

    if not isinstance(value, dict):
        return 0, "document_boundaries.json must contain a JSON object."

    if value.get("schema_version") != "1.0":
        return 0, 'document_boundaries.json schema_version must be "1.0".'

    results = value.get("results")

    if not isinstance(results, list):
        return 0, "document_boundaries.json must contain a results list."

    return (
        sum(
            1
            for item in results
            if isinstance(item, dict)
            and item.get("boundary_result") == "confirmed_multi_document"
        ),
        "",
    )


def stage_complete(
    stage: StageDefinition,
    paths: dict[str, Path],
) -> tuple[bool, list[str]]:
    """Return completion status and safe errors for one stage."""
    errors: list[str] = []

    if stage.stage_number == 6:
        complete, error = inventory_has_enrichment_columns(paths["inventory"])
        return complete, [error] if error else []

    if stage.stage_number == 8:
        confirmed_count, error = confirmed_boundary_count(paths["document_boundaries"])
        if error:
            return False, [error]

        if confirmed_count == 0:
            return True, []

        if path_complete(paths["split_inventory"]):
            return True, []

        return (
            False,
            [
                "Confirmed boundaries exist, but split inventory is missing: "
                f"{paths['split_inventory']}"
            ],
        )

    for artifact_name in stage.required_artifact_names:
        if not path_complete(paths[artifact_name]):
            errors.append(f"Missing artifact: {paths[artifact_name]}")

    return not errors, errors


def build_stage_entry(
    stage: StageDefinition,
    paths: dict[str, Path],
) -> tuple[dict[str, object], list[str]]:
    """Build one safe status entry."""
    complete, errors = stage_complete(stage, paths)
    required_artifacts = [
        str(paths[name])
        for name in stage.required_artifact_names
    ]

    return (
        {
            "stage_number": stage.stage_number,
            "pipeline_id": stage.pipeline_id,
            "status": "complete" if complete else "incomplete",
            "required_artifacts": required_artifacts,
        },
        errors,
    )


def inspect_stage1_status(
    target_folder: Path,
) -> dict[str, object]:
    """Inspect Stage-1 progress from current artifacts only."""
    target = resolve_target_folder(target_folder)
    paths = artifact_paths(target)
    stages: list[dict[str, object]] = []
    safe_errors: list[str] = []
    completed: list[str] = []
    earliest_incomplete: int | None = None

    for stage in STAGE_DEFINITIONS:
        entry, errors = build_stage_entry(stage, paths)
        stages.append(entry)

        if entry["status"] == "complete":
            completed.append(stage.pipeline_id)
        elif earliest_incomplete is None:
            earliest_incomplete = stage.stage_number

        if errors and not safe_errors:
            safe_errors.extend(errors)

    next_stage = earliest_incomplete
    current_stage = (
        len(STAGE_DEFINITIONS)
        if next_stage is None
        else max(0, next_stage - 1)
    )

    return {
        "target_folder": str(target),
        "current_stage": current_stage,
        "next_stage": next_stage,
        "completed": completed,
        "stages": stages,
        "artifacts": {
            name: str(path)
            for name, path in paths.items()
        },
        "safe_errors": safe_errors,
    }
