"""Build a managed-folder final inventory from observed and logical documents."""

from __future__ import annotations

import csv
from datetime import datetime, timezone
import json
from pathlib import Path
from tempfile import NamedTemporaryFile
from typing import Any

from actions.load_managed_folder_context import load_managed_folder_context


FINAL_INVENTORY_COLUMNS = [
    "file_id",
    "folder_code",
    "current_path",
    "original_filename",
    "logical_source_path",
    "source_page_range",
    "file_type",
    "size_bytes",
    "page_count",
    "issuer",
    "document_type",
    "canonical_document_type",
    "document_issue_date",
    "relevant_time_value",
    "relevant_time_role",
    "document_number",
    "layout_id",
    "layout_version",
    "text_source",
    "boundary_result",
    "extraction_status",
    "confidence",
    "last_inspected_at",
]


def _read_csv(path: Path) -> tuple[list[dict[str, str]], list[str]]:
    if not path.exists():
        return [], []

    with path.open("r", encoding="utf-8", newline="") as handle:
        reader = csv.DictReader(handle)
        rows = [
            {key: value or "" for key, value in row.items()}
            for row in reader
        ]
        return rows, list(reader.fieldnames or [])


def _write_csv_atomic(
    *,
    path: Path,
    rows: list[dict[str, str]],
    fieldnames: list[str],
) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)

    with NamedTemporaryFile(
        "w",
        encoding="utf-8",
        newline="",
        dir=path.parent,
        delete=False,
    ) as handle:
        temporary_path = Path(handle.name)
        writer = csv.DictWriter(handle, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)

    temporary_path.replace(path)


def _read_boundaries(path: Path) -> dict[str, Any]:
    if not path.exists():
        return {"files": []}

    value = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(value, dict):
        raise ValueError(f"Document boundaries must be a JSON object: {path}")
    return value


def _confirmed_boundaries_by_source(
    boundaries: dict[str, Any],
) -> dict[str, dict[str, Any]]:
    files = boundaries.get("results", boundaries.get("files", []))
    if not isinstance(files, list):
        return {}

    result: dict[str, dict[str, Any]] = {}
    for item in files:
        if not isinstance(item, dict):
            continue
        if item.get("boundary_result") != "confirmed_multi_document":
            continue
        source_pdf = item.get("source_pdf")
        documents = item.get("documents")
        if isinstance(source_pdf, str) and isinstance(documents, list):
            result[str(Path(source_pdf).expanduser().resolve())] = item

    return result


def _row_path(row: dict[str, str], target_folder: Path) -> Path:
    current_path = row.get("current_path", "")
    path = Path(current_path)
    return path if path.is_absolute() else target_folder / path


def _source_key(row: dict[str, str]) -> tuple[str, str, str]:
    return (
        row.get("current_path", ""),
        row.get("logical_source_path", ""),
        row.get("source_page_range", ""),
    )


def _backup_existing(path: Path, history_path: Path) -> Path:
    history_path.mkdir(parents=True, exist_ok=True)
    timestamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    backup_path = history_path / f"inventory_backup_{timestamp}.csv"
    backup_path.write_bytes(path.read_bytes())
    return backup_path


def _ordered_fieldnames(existing_fieldnames: list[str]) -> list[str]:
    additional = [
        fieldname
        for fieldname in existing_fieldnames
        if fieldname not in FINAL_INVENTORY_COLUMNS
    ]
    return [*FINAL_INVENTORY_COLUMNS, *additional]


def _normalize_row(
    *,
    row: dict[str, str],
    fieldnames: list[str],
    folder_code: str,
    inspected_at: str,
) -> dict[str, str]:
    normalized = {fieldname: row.get(fieldname, "") for fieldname in fieldnames}
    normalized["folder_code"] = folder_code
    normalized["last_inspected_at"] = (
        normalized.get("last_inspected_at") or inspected_at
    )
    return normalized


def _logical_document_row(
    *,
    source_row: dict[str, str],
    document: dict[str, Any],
    split_row: dict[str, str] | None,
    fieldnames: list[str],
    folder_code: str,
    inspected_at: str,
) -> dict[str, str]:
    start_page = document.get("start_page", "")
    end_page = document.get("end_page", "")
    row = _normalize_row(
        row=source_row,
        fieldnames=fieldnames,
        folder_code=folder_code,
        inspected_at=inspected_at,
    )
    row["file_id"] = ""
    row["logical_source_path"] = source_row.get("current_path", "")
    row["source_page_range"] = f"{start_page}-{end_page}"
    row["page_count"] = str(int(end_page) - int(start_page) + 1)
    if split_row is not None:
        row["current_path"] = split_row.get("current_path", row["current_path"])
        row["size_bytes"] = split_row.get("size_bytes", row["size_bytes"])
        row["page_count"] = split_row.get("page_count", row["page_count"])
    row["issuer"] = str(document.get("issuer", ""))
    row["document_type"] = str(
        document.get("document_type")
        or document.get("suspected_document_type")
        or ""
    )
    row["canonical_document_type"] = str(
        document.get("canonical_document_type", "")
    )
    row["document_issue_date"] = ""
    row["relevant_time_value"] = ""
    row["relevant_time_role"] = ""
    row["document_number"] = ""
    row["layout_id"] = ""
    row["layout_version"] = ""
    row["boundary_result"] = "LOGICAL_DOCUMENT"
    row["extraction_status"] = (
        "logical_document"
        if split_row is not None
        else "logical_document_split_pending"
    )
    row["confidence"] = str(document.get("confidence", ""))
    return row


def _split_rows_by_source(
    *,
    split_documents_path: Path,
) -> dict[tuple[str, str], dict[str, str]]:
    split_inventory_path = split_documents_path / "inventory.csv"
    rows, _fieldnames = _read_csv(split_inventory_path)
    split_rows: dict[tuple[str, str], dict[str, str]] = {}

    for row in rows:
        logical_source_path = row.get("logical_source_path", "")
        source_page_range = row.get("source_page_range", "")
        if logical_source_path and source_page_range:
            split_rows[(logical_source_path, source_page_range)] = row

    return split_rows


def _assign_file_ids(
    *,
    rows: list[dict[str, str]],
    existing_rows: list[dict[str, str]],
    folder_code: str,
) -> None:
    existing_ids = {
        _source_key(row): row.get("file_id", "")
        for row in existing_rows
        if row.get("file_id")
    }
    used_ids = {
        row_id
        for row_id in existing_ids.values()
        if row_id
    }
    next_number = 1

    for row in rows:
        existing_id = existing_ids.get(_source_key(row), "")
        if existing_id and existing_id not in used_ids - {existing_id}:
            row["file_id"] = existing_id
            continue

        while True:
            candidate = f"{folder_code}-F-{next_number:06d}"
            next_number += 1
            if candidate not in used_ids:
                used_ids.add(candidate)
                row["file_id"] = candidate
                break


def build_final_inventory(
    target_folder: Path,
    *,
    boundaries_path: Path | None = None,
    output_path: Path | None = None,
) -> dict[str, object]:
    """Replace `_orsi/inventory.csv` with a final logical-document inventory."""
    context = load_managed_folder_context(target_folder)
    target_folder = context["target_folder"]
    assert isinstance(target_folder, Path)
    inventory_path = context["inventory_path"]
    assert isinstance(inventory_path, Path)
    history_path = context["history_path"]
    assert isinstance(history_path, Path)
    split_documents_path = context["split_documents_path"]
    assert isinstance(split_documents_path, Path)
    folder_code = str(context["folder_code"])
    output_path = output_path or inventory_path
    boundaries_path = boundaries_path or context["document_boundaries_path"]
    assert isinstance(boundaries_path, Path)

    existing_rows, existing_fieldnames = _read_csv(inventory_path)
    fieldnames = _ordered_fieldnames(existing_fieldnames)
    boundaries = _read_boundaries(boundaries_path)
    confirmed_boundaries = _confirmed_boundaries_by_source(boundaries)
    split_rows = _split_rows_by_source(split_documents_path=split_documents_path)
    inspected_at = datetime.now(timezone.utc).isoformat()
    final_rows: list[dict[str, str]] = []
    logical_rows_created = 0

    for existing_row in existing_rows:
        absolute_path = str(_row_path(existing_row, target_folder).resolve())
        boundary = confirmed_boundaries.get(absolute_path)
        source_row = _normalize_row(
            row=existing_row,
            fieldnames=fieldnames,
            folder_code=folder_code,
            inspected_at=inspected_at,
        )

        if boundary is None:
            source_row["boundary_result"] = (
                source_row.get("boundary_result") or "SINGLE_DOCUMENT"
            )
            source_row["extraction_status"] = (
                source_row.get("extraction_status") or "observed_file"
            )
            final_rows.append(source_row)
            continue

        source_row["boundary_result"] = "SOURCE_MULTI_DOCUMENT"
        source_row["extraction_status"] = "source_multi_document"
        source_row["confidence"] = str(boundary.get("confidence", ""))
        source_row["layout_id"] = ""
        final_rows.append(source_row)

        for document in boundary.get("documents", []):
            if isinstance(document, dict):
                logical_document = dict(document)
                logical_document["issuer"] = (
                    logical_document.get("issuer")
                    or boundary.get("issuer", "")
                )
                logical_document["confidence"] = (
                    logical_document.get("confidence")
                    or boundary.get("confidence", "")
                )
                page_range = (
                    f"{document.get('start_page', '')}-"
                    f"{document.get('end_page', '')}"
                )
                final_rows.append(
                    _logical_document_row(
                        source_row=existing_row,
                        document=logical_document,
                        split_row=split_rows.get(
                            (absolute_path, page_range)
                        ),
                        fieldnames=fieldnames,
                        folder_code=folder_code,
                        inspected_at=inspected_at,
                    )
                )
                logical_rows_created += 1

    _assign_file_ids(
        rows=final_rows,
        existing_rows=existing_rows,
        folder_code=folder_code,
    )

    changed = True
    backup_path = None
    if output_path.exists():
        current_text = output_path.read_text(encoding="utf-8")
        with NamedTemporaryFile(
            "w",
            encoding="utf-8",
            newline="",
            dir=output_path.parent,
            delete=False,
        ) as handle:
            temporary_compare_path = Path(handle.name)
            writer = csv.DictWriter(handle, fieldnames=fieldnames)
            writer.writeheader()
            writer.writerows(final_rows)
        new_text = temporary_compare_path.read_text(encoding="utf-8")
        temporary_compare_path.unlink()
        changed = current_text != new_text
        if changed:
            backup_path = _backup_existing(output_path, history_path)

    if changed:
        _write_csv_atomic(
            path=output_path,
            rows=final_rows,
            fieldnames=fieldnames,
        )

    return {
        "target_folder": str(target_folder),
        "inventory_path": str(output_path),
        "rows_written": len(final_rows),
        "logical_rows_created": logical_rows_created,
        "changed": changed,
        "backup_path": str(backup_path) if backup_path is not None else None,
        "columns": fieldnames,
    }
