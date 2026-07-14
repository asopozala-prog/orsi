from __future__ import annotations

import csv
from pathlib import Path
from typing import Any


ORSI_FOLDER_NAME = "_orsi"
MAIN_INVENTORY_NAME = "inventory.csv"
FOLDER_TREE_NAME = "folder_tree.txt"
SPLIT_FOLDER_NAME = "split_documents"
SPLIT_INVENTORY_NAME = "inventory.csv"
MANY_PAGES_THRESHOLD = 4
LARGE_PDF_SIZE_BYTES = 10 * 1024 * 1024


def count_inventory_rows(inventory_path: Path) -> int:
    if not inventory_path.exists():
        return 0

    with inventory_path.open(
        "r",
        encoding="utf-8",
        newline="",
    ) as file:
        return sum(1 for _ in csv.DictReader(file))


def read_boundary_status(
    inventory_path: Path,
) -> dict[str, Any]:
    """
    Read persisted boundary results from the main inventory.

    Boundary detection is considered completed only when the CSV contains
    at least one non-empty boundary_result value.
    """
    if not inventory_path.exists():
        return {
            "boundary_completed": False,
            "boundary_rows": 0,
            "multiple_document_rows": 0,
        }

    boundary_rows = 0
    multiple_document_rows = 0

    with inventory_path.open(
        "r",
        encoding="utf-8",
        newline="",
    ) as file:
        reader = csv.DictReader(file)

        if "boundary_result" not in (reader.fieldnames or []):
            return {
                "boundary_completed": False,
                "boundary_rows": 0,
                "multiple_document_rows": 0,
            }

        for row in reader:
            result = (row.get("boundary_result") or "").strip()

            if not result:
                continue

            boundary_rows += 1

            if result.startswith("MULTIPLE_DOCUMENTS"):
                multiple_document_rows += 1

    return {
        "boundary_completed": boundary_rows > 0,
        "boundary_rows": boundary_rows,
        "multiple_document_rows": multiple_document_rows,
    }


def boundary_candidate_reasons(row: dict[str, str]) -> list[str]:
    reasons: list[str] = []

    try:
        page_count = int(row.get("page_count") or 0)
    except ValueError:
        page_count = 0

    try:
        size_bytes = int(row.get("size_bytes") or 0)
    except ValueError:
        size_bytes = 0

    if page_count >= MANY_PAGES_THRESHOLD:
        reasons.append(f"{page_count} pages")

    if size_bytes >= LARGE_PDF_SIZE_BYTES:
        reasons.append(f"{size_bytes / (1024 * 1024):.1f} MB")

    return reasons


def row_int(
    row: dict[str, str],
    key: str,
) -> int:
    try:
        return int(row.get(key) or 0)
    except ValueError:
        return 0


def read_boundary_candidates(
    inventory_path: Path,
) -> list[dict[str, Any]]:
    if not inventory_path.exists():
        return []

    candidates: list[dict[str, Any]] = []

    with inventory_path.open(
        "r",
        encoding="utf-8",
        newline="",
    ) as file:
        for row in csv.DictReader(file):
            if (row.get("file_type") or "").upper() != "PDF":
                continue

            if (row.get("boundary_result") or "").strip():
                continue

            reasons = boundary_candidate_reasons(row)

            if not reasons:
                continue

            candidates.append({
                "current_path": row.get("current_path", ""),
                "original_filename": row.get(
                    "original_filename",
                    Path(row.get("current_path", "")).name,
                ),
                "size_bytes": row_int(row, "size_bytes"),
                "page_count": row_int(row, "page_count"),
                "boundary_candidate_reasons": reasons,
            })

    candidates.sort(
        key=lambda candidate: (
            candidate["page_count"],
            candidate["size_bytes"],
        ),
        reverse=True,
    )

    return candidates


def parse_boundary_documents(
    boundary_result: str,
) -> list[dict[str, int]]:
    if "| pages " not in boundary_result:
        return []

    page_ranges = boundary_result.split(
        "| pages ",
        1,
    )[1].split(" | ")

    documents: list[dict[str, int]] = []

    for index, page_range in enumerate(page_ranges, start=1):
        if "-" in page_range:
            start_text, end_text = page_range.split("-", 1)
        else:
            start_text = page_range
            end_text = page_range

        try:
            start_page = int(start_text.strip())
            end_page = int(end_text.strip())
        except ValueError:
            continue

        documents.append({
            "document_number": index,
            "start_page": start_page,
            "end_page": end_page,
            "page_count": end_page - start_page + 1,
            "boundary_confidence": 0,
            "boundary_reasons": ["persisted inventory result"],
        })

    return documents


def read_split_boundary_results(
    inventory_path: Path,
) -> list[dict[str, Any]]:
    if not inventory_path.exists():
        return []

    results: list[dict[str, Any]] = []

    with inventory_path.open(
        "r",
        encoding="utf-8",
        newline="",
    ) as file:
        for row in csv.DictReader(file):
            boundary_result = (
                row.get("boundary_result") or ""
            ).strip()

            if not boundary_result.startswith("MULTIPLE_DOCUMENTS"):
                continue

            documents = parse_boundary_documents(boundary_result)

            if not documents:
                continue

            current_path = row.get("current_path", "")

            results.append({
                "pdf": current_path,
                "filename": row.get(
                    "original_filename",
                    Path(current_path).name,
                ),
                "boundary_result": {
                    "document_count": len(documents),
                    "documents": documents,
                },
            })

    return results


def inspect_folder_status(
    target_folder: Path,
) -> dict[str, Any]:
    """
    Inspect existing Orsi management files and infer workflow progress.
    """
    target_folder = target_folder.expanduser().resolve()

    if not target_folder.exists():
        raise FileNotFoundError(
            f"Folder does not exist: {target_folder}"
        )

    if not target_folder.is_dir():
        raise NotADirectoryError(
            f"Not a folder: {target_folder}"
        )

    orsi_folder = target_folder / ORSI_FOLDER_NAME
    folder_tree_path = orsi_folder / FOLDER_TREE_NAME
    inventory_path = orsi_folder / MAIN_INVENTORY_NAME

    split_folder = orsi_folder / SPLIT_FOLDER_NAME
    split_inventory_path = split_folder / SPLIT_INVENTORY_NAME

    preview_completed = folder_tree_path.exists()
    inventory_completed = inventory_path.exists()
    split_completed = split_inventory_path.exists()

    boundary_status = read_boundary_status(inventory_path)
    boundary_candidates = read_boundary_candidates(inventory_path)
    split_boundary_results = read_split_boundary_results(inventory_path)

    if split_completed:
        next_step = "review_split_inventory"
    elif boundary_status["boundary_completed"]:
        next_step = "split_documents"
    elif inventory_completed:
        next_step = "detect_boundaries"
    elif preview_completed:
        next_step = "create_inventory"
    else:
        next_step = "start_preview"

    completed_steps: list[str] = []

    if preview_completed:
        completed_steps.append("folder_preview")

    if inventory_completed:
        completed_steps.append("inventory")

    if boundary_status["boundary_completed"]:
        completed_steps.append("boundary_detection")

    if split_completed:
        completed_steps.append("document_split")

    return {
        "target_folder": str(target_folder),
        "orsi_folder": str(orsi_folder),
        "preview_completed": preview_completed,
        "inventory_completed": inventory_completed,
        "boundary_completed": boundary_status["boundary_completed"],
        "split_completed": split_completed,
        "completed_steps": completed_steps,
        "next_step": next_step,
        "inventory_path": (
            str(inventory_path)
            if inventory_completed
            else ""
        ),
        "inventory_rows": count_inventory_rows(inventory_path),
        "boundary_rows": boundary_status["boundary_rows"],
        "multiple_document_rows": (
            boundary_status["multiple_document_rows"]
        ),
        "boundary_candidate_count": len(boundary_candidates),
        "boundary_candidates": boundary_candidates,
        "boundary_results": split_boundary_results,
        "split_folder": (
            str(split_folder)
            if split_folder.exists()
            else ""
        ),
        "split_inventory_path": (
            str(split_inventory_path)
            if split_completed
            else ""
        ),
        "split_inventory_rows": count_inventory_rows(
            split_inventory_path
        ),
    }
