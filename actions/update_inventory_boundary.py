"""
Persist document-boundary results into an existing inventory CSV.

Responsibilities:
- Match boundary results to inventory rows by current_path.
- Add boundary_result only when needed.
- Put detected multi-document PDFs at the top.
- Preserve every existing inventory column and row.
- Write atomically without modifying source PDFs.
"""

from __future__ import annotations

import csv
import os
from pathlib import Path
from typing import Any


BOUNDARY_COLUMN = "boundary_result"


def format_page_ranges(documents: list[dict[str, Any]]) -> str:
    ranges: list[str] = []

    for document in documents:
        start_page = int(document["start_page"])
        end_page = int(document["end_page"])

        if start_page == end_page:
            ranges.append(f"{start_page}")
        else:
            ranges.append(f"{start_page}-{end_page}")

    return " | ".join(ranges)


def format_boundary_result(item: dict[str, Any]) -> str:
    """
    Convert one detector result into a compact CSV value.
    """
    if item.get("error"):
        return f"UNCERTAIN: {item['error']}"

    detection = item.get("boundary_result") or {}
    document_count = int(detection.get("document_count", 0))
    documents = detection.get("documents") or []

    if document_count <= 0:
        return "UNCERTAIN"

    if document_count == 1:
        return "ONE_DOCUMENT"

    page_ranges = format_page_ranges(documents)

    return (
        f"MULTIPLE_DOCUMENTS: {document_count} units"
        f" | pages {page_ranges}"
    )


def row_priority(row: dict[str, str]) -> int:
    """
    Sort attention-worthy rows to the top.

    0: multiple documents
    1: uncertain boundary result
    2: one document confirmed
    3: not inspected
    """
    result = (row.get(BOUNDARY_COLUMN) or "").strip()

    if result.startswith("MULTIPLE_DOCUMENTS"):
        return 0

    if result.startswith("UNCERTAIN"):
        return 1

    if result == "ONE_DOCUMENT":
        return 2

    return 3


def update_inventory_boundaries(
    inventory_path: Path,
    boundary_results: list[dict[str, Any]],
) -> dict[str, int]:
    """
    Update one existing inventory CSV with boundary results.
    """
    inventory_path = inventory_path.expanduser().resolve()

    if not inventory_path.exists():
        raise FileNotFoundError(
            f"Inventory does not exist: {inventory_path}"
        )

    with inventory_path.open(
        "r",
        encoding="utf-8",
        newline="",
    ) as input_file:
        reader = csv.DictReader(input_file)
        fieldnames = list(reader.fieldnames or [])
        rows = list(reader)

    if not fieldnames:
        raise ValueError(
            f"Inventory has no header: {inventory_path}"
        )

    if "current_path" not in fieldnames:
        raise ValueError(
            "Inventory does not contain current_path."
        )

    if BOUNDARY_COLUMN not in fieldnames:
        fieldnames.append(BOUNDARY_COLUMN)

    results_by_path: dict[str, str] = {}

    for item in boundary_results:
        raw_path = item.get("pdf")

        if not raw_path:
            continue

        normalized_path = str(
            Path(str(raw_path)).expanduser().resolve()
        )

        results_by_path[normalized_path] = format_boundary_result(item)

    updated_rows = 0
    multiple_document_rows = 0
    uncertain_rows = 0

    for row in rows:
        raw_path = row.get("current_path", "")

        if not raw_path:
            continue

        normalized_path = str(
            Path(raw_path).expanduser().resolve()
        )

        result = results_by_path.get(normalized_path)

        if result is None:
            continue

        row[BOUNDARY_COLUMN] = result
        updated_rows += 1

        if result.startswith("MULTIPLE_DOCUMENTS"):
            multiple_document_rows += 1
        elif result.startswith("UNCERTAIN"):
            uncertain_rows += 1

    rows.sort(
        key=lambda row: (
            row_priority(row),
            row.get("current_path", ""),
        )
    )

    temporary_path = inventory_path.with_suffix(
        inventory_path.suffix + ".tmp"
    )

    with temporary_path.open(
        "w",
        encoding="utf-8",
        newline="",
    ) as output_file:
        writer = csv.DictWriter(
            output_file,
            fieldnames=fieldnames,
            extrasaction="ignore",
        )
        writer.writeheader()
        writer.writerows(rows)

    os.replace(temporary_path, inventory_path)

    return {
        "rows_updated": updated_rows,
        "multiple_document_rows": multiple_document_rows,
        "uncertain_rows": uncertain_rows,
    }