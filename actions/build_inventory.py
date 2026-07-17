from __future__ import annotations

import csv
import hashlib
from datetime import datetime
from pathlib import Path
from typing import Callable, Iterable

from pypdf import PdfReader

from actions.detect_layout import detect_layout
from actions.first_pass_detection import detect_pdf_first_pass
from actions.keyword_detector import detect_keywords


CANONICAL_COLUMNS = [
    "file_id",
    "current_path",
    "folder",
    "original_filename",
    "size_bytes",
    "file_type",
    "page_count",
    "text_source",
    "keywords",
    "created_date",
    "layout_id",
    "layout_name",
    "issuer",
    "document_type",
    "canonical_document_type",
    "issued_date_or_time_frame",
    "document_number",
    "updated_filename",
    "boundary_result",
    "ai_review_summary",
    "review_ai",
    "attention",
    "notes",
    "extraction_status",
    "last_inspected_at",
]

MANAGEMENT_FILENAMES = {
    ".DS_Store",
    "folder_tree.txt",
    "inventory.csv",
    "review_queue.csv",
    "shelf_report.txt",
}

INTERNAL_FOLDER_NAMES = {
    "__pycache__",
    ".git",
    ".venv",
}


def make_file_id(category_code: str, file_path: Path) -> str:
    """
    Build a stable local file identifier from original filesystem evidence.
    """
    stat = file_path.stat()

    created_ns = getattr(
        stat,
        "st_birthtime_ns",
        stat.st_ctime_ns,
    )

    raw = (
        f"{category_code}|"
        f"{file_path.name}|"
        f"{created_ns}|"
        f"{stat.st_size}"
    )

    digest = hashlib.sha256(
        raw.encode("utf-8")
    ).hexdigest()[:16]

    return f"{category_code}_{digest}"


def get_created_date(file_path: Path) -> str:
    """
    Return the filesystem creation date.

    macOS provides st_birthtime. Other systems fall back to st_ctime.
    """
    stat = file_path.stat()
    timestamp = getattr(stat, "st_birthtime", stat.st_ctime)

    return datetime.fromtimestamp(timestamp).isoformat(
        timespec="seconds"
    )


def get_file_type(file_path: Path) -> str:
    suffix = file_path.suffix.lower().lstrip(".")

    if suffix:
        return suffix.upper()

    return "NO_EXTENSION"


def get_pdf_page_count(file_path: Path) -> int | str:
    try:
        return len(PdfReader(str(file_path)).pages)
    except Exception:
        return ""


def visible_columns(
    rows: list[dict[str, object]],
) -> list[str]:
    """
    Hide canonical columns that contain no values in any row.
    """
    return [
        column
        for column in CANONICAL_COLUMNS
        if any(
            row.get(column) not in ("", None)
            for row in rows
        )
    ]


def should_skip_file(
    file_path: Path,
    shelf_root: Path,
    inventory_path: Path,
) -> bool:
    if file_path.resolve() == inventory_path.resolve():
        return True

    if file_path.name in MANAGEMENT_FILENAMES:
        return True

    relative_parts = file_path.relative_to(shelf_root).parts

    return any(
        part.startswith("_")
        or part in INTERNAL_FOLDER_NAMES
        for part in relative_parts[:-1]
    )


def build_inventory(
    shelf_root: Path,
    inventory_path: Path,
    parsers: Iterable[Callable] | None = None,
    category_code: str = "FILE",
    keyword_rules=None,
) -> int:
    """
    Build a universal first-pass inventory.

    Optional shelf parsers and keyword rules may enrich known folders,
    while universal filesystem facts remain independent.
    """
    shelf_root = shelf_root.expanduser().resolve()
    inventory_path = inventory_path.expanduser().resolve()
    parser_list = list(parsers or [])

    if not shelf_root.exists():
        raise FileNotFoundError(
            f"Folder does not exist: {shelf_root}"
        )

    if not shelf_root.is_dir():
        raise NotADirectoryError(
            f"Not a folder: {shelf_root}"
        )

    rows: list[dict[str, object]] = []

    for file_path in sorted(shelf_root.rglob("*")):
        if not file_path.is_file():
            continue

        if should_skip_file(
            file_path,
            shelf_root,
            inventory_path,
        ):
            continue

        page_count: int | str = ""
        text_source = ""
        keywords = ""
        shelf_metadata: dict[str, object] = {}

        if file_path.suffix.lower() == ".pdf":
            page_count = get_pdf_page_count(file_path)

            try:
                first_pass = detect_pdf_first_pass(file_path)

                text_source = str(
                    first_pass.get("text_source", "")
                )

                keyword_result = detect_keywords(
                    text=str(
                        first_pass.get("first_page_text", "")
                    ),
                    filename=file_path.name,
                    folder=file_path.parent,
                    candidate_title=str(
                        first_pass.get("candidate_title", "")
                    ),
                    candidate_issuer=str(
                        first_pass.get("candidate_issuer", "")
                    ),
                    folder_rules=keyword_rules,
                )

                keywords = str(
                    keyword_result.get("keywords_csv", "")
                )

            except Exception:
                text_source = "unreadable"

            if parser_list:
                shelf_metadata = (
                    detect_layout(file_path, parser_list) or {}
                )

        rows.append({
            "file_id": make_file_id(
                category_code,
                file_path,
            ),
            "current_path": str(file_path),
            "folder": str(file_path.parent),
            "original_filename": file_path.name,
            "size_bytes": file_path.stat().st_size,
            "file_type": get_file_type(file_path),
            "page_count": page_count,
            "text_source": text_source,
            "keywords": keywords,
            "created_date": get_created_date(file_path),
            "layout_id": shelf_metadata.get("layout_id", ""),
            "layout_name": shelf_metadata.get("layout_name", ""),
            "issuer": shelf_metadata.get("issuer", ""),
            "document_type": shelf_metadata.get(
                "document_type",
                "",
            ),
            "canonical_document_type": "",
            "issued_date_or_time_frame": shelf_metadata.get(
                "issued_date_or_time_frame",
                "",
            ),
            "document_number": shelf_metadata.get(
                "document_number",
                "",
            ),
            "updated_filename": shelf_metadata.get(
                "updated_filename",
                "",
            ),
            "boundary_result": "",
            "ai_review_summary": "",
            "review_ai": "",
            "attention": "",
            "notes": "",
            "extraction_status": "",
            "last_inspected_at": "",
        })

    inventory_path.parent.mkdir(
        parents=True,
        exist_ok=True,
    )

    with inventory_path.open(
        "w",
        newline="",
        encoding="utf-8",
    ) as output_file:
        writer = csv.DictWriter(
            output_file,
            fieldnames=CANONICAL_COLUMNS,
            extrasaction="ignore",
        )

        writer.writeheader()
        writer.writerows(rows)

    return len(rows)
