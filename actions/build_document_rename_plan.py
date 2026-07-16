"""Build a safe proposed rename plan from the final inventory."""

from __future__ import annotations

import csv
import json
from pathlib import Path
from tempfile import NamedTemporaryFile
from typing import Any

from actions.load_managed_folder_context import load_managed_folder_context


READY_STATUSES = {"ready", "collision_resolved"}


def _read_csv(path: Path) -> list[dict[str, str]]:
    with path.open("r", encoding="utf-8", newline="") as handle:
        return [
            {key: value or "" for key, value in row.items()}
            for row in csv.DictReader(handle)
        ]


def _write_json_atomic(path: Path, value: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with NamedTemporaryFile(
        "w",
        encoding="utf-8",
        dir=path.parent,
        delete=False,
    ) as handle:
        temporary_path = Path(handle.name)
        json.dump(value, handle, ensure_ascii=False, indent=2)
        handle.write("\n")
    temporary_path.replace(path)


def _safe_part(value: str) -> str:
    cleaned_characters: list[str] = []
    previous_was_separator = False

    for character in value.strip():
        if character.isalnum() or character in "._-":
            cleaned_characters.append(character)
            previous_was_separator = False
        elif not previous_was_separator:
            cleaned_characters.append("_")
            previous_was_separator = True

    return "".join(cleaned_characters).strip("._-")


def _current_path(row: dict[str, str], target_folder: Path) -> Path:
    path = Path(row.get("current_path", ""))
    return path if path.is_absolute() else target_folder / path


def _resolve_candidate_name(
    *,
    row: dict[str, str],
    current_path: Path,
    used_names: set[str],
) -> tuple[str, str, list[str]]:
    reasons: list[str] = []

    if row.get("boundary_result") == "SOURCE_MULTI_DOCUMENT":
        return "uncertain", current_path.name, ["source multi-document row"]

    issuer = _safe_part(row.get("issuer", ""))
    document_type = _safe_part(
        row.get("canonical_document_type")
        or row.get("document_type", "")
    )
    relevant_time = _safe_part(row.get("relevant_time_value", ""))

    if not issuer or not document_type:
        return "uncertain", current_path.name, ["issuer or document type missing"]

    if not relevant_time:
        return (
            "needs_rule",
            current_path.name,
            ["inventory relevant_time_value is empty"],
        )

    extension = current_path.suffix.casefold() or ".pdf"
    base_name = f"{issuer}_{document_type}_{relevant_time}"
    candidate = f"{base_name}{extension}"
    status = "ready"

    if candidate == current_path.name:
        return "unchanged", candidate, ["filename already matches plan"]

    normalized_candidate = candidate.casefold()
    if normalized_candidate in used_names:
        document_number = _safe_part(row.get("document_number", ""))
        if document_number:
            candidate = f"{base_name}_{document_number}{extension}"
            normalized_candidate = candidate.casefold()

    if normalized_candidate in used_names:
        suffix = 2
        while True:
            candidate = f"{base_name}_{suffix:02d}{extension}"
            normalized_candidate = candidate.casefold()
            if normalized_candidate not in used_names:
                break
            suffix += 1

    if candidate != f"{base_name}{extension}":
        status = "collision_resolved"
        reasons.append("filename collision resolved")

    used_names.add(candidate.casefold())
    return status, candidate, reasons


def build_document_rename_plan(
    target_folder: Path,
    *,
    inventory_path: Path | None = None,
    output_path: Path | None = None,
) -> dict[str, object]:
    """Write a JSON rename plan without renaming files."""
    context = load_managed_folder_context(target_folder)
    target_folder = context["target_folder"]
    assert isinstance(target_folder, Path)
    inventory_path = inventory_path or context["inventory_path"]
    output_path = output_path or context["document_rename_plan_path"]
    assert isinstance(inventory_path, Path)
    assert isinstance(output_path, Path)

    rows = _read_csv(inventory_path)
    used_names = {
        _current_path(row, target_folder).name.casefold()
        for row in rows
        if row.get("current_path")
    }
    items: list[dict[str, object]] = []

    for row in rows:
        current_path = _current_path(row, target_folder)
        status, planned_name, reasons = _resolve_candidate_name(
            row=row,
            current_path=current_path,
            used_names=used_names,
        )
        planned_path = current_path.with_name(planned_name)

        items.append(
            {
                "file_id": row.get("file_id", ""),
                "current_path": str(current_path),
                "planned_path": str(planned_path),
                "original_filename": row.get("original_filename", ""),
                "status": status,
                "reasons": reasons,
                "issuer": row.get("issuer", ""),
                "document_type": row.get("document_type", ""),
                "canonical_document_type": row.get(
                    "canonical_document_type",
                    "",
                ),
                "relevant_time_value": row.get("relevant_time_value", ""),
                "relevant_time_role": row.get("relevant_time_role", ""),
                "document_number": row.get("document_number", ""),
            }
        )

    plan = {
        "target_folder": str(target_folder),
        "inventory_path": str(inventory_path),
        "rename_plan_path": str(output_path),
        "items": items,
    }
    _write_json_atomic(output_path, plan)

    return {
        "target_folder": str(target_folder),
        "rename_plan_path": str(output_path),
        "items": len(items),
        "ready": sum(1 for item in items if item["status"] in READY_STATUSES),
        "needs_rule": sum(1 for item in items if item["status"] == "needs_rule"),
        "uncertain": sum(1 for item in items if item["status"] == "uncertain"),
    }
