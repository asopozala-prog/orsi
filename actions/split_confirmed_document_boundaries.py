"""Split confirmed multi-document boundary results into logical PDFs."""

from __future__ import annotations

import csv
from datetime import UTC, datetime
import io
import json
from pathlib import Path
from tempfile import NamedTemporaryFile
from typing import Any

from pypdf import PdfReader

from actions.document_splitter import write_pdf_page_range


BOUNDARY_SCHEMA_VERSION = "1.0"
SPLIT_INVENTORY_COLUMNS = [
    "split_file_id",
    "current_path",
    "original_filename",
    "logical_source_path",
    "source_page_range",
    "source_document_number",
    "file_type",
    "size_bytes",
    "page_count",
    "issuer",
    "document_type",
    "canonical_document_type",
    "boundary_confidence",
    "boundary_method",
    "created_at",
]


class SplitConfirmedBoundariesError(RuntimeError):
    """Raised when confirmed boundary splitting cannot proceed safely."""


def utc_now_iso() -> str:
    """Return a UTC ISO-8601 timestamp."""
    return datetime.now(UTC).isoformat().replace("+00:00", "Z")


def read_json_object(path: Path) -> dict[str, Any]:
    """Read a UTF-8 JSON object."""
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError as error:
        raise SplitConfirmedBoundariesError(
            f"Boundary JSON does not exist: {path}"
        ) from error
    except json.JSONDecodeError as error:
        raise SplitConfirmedBoundariesError(
            f"Boundary JSON is not valid JSON: {path}"
        ) from error

    if not isinstance(value, dict):
        raise SplitConfirmedBoundariesError("Boundary JSON must be an object.")

    return value


def pdf_page_count(path: Path) -> int:
    """Return the number of pages in one PDF."""
    return len(PdfReader(str(path)).pages)


def parse_positive_int(value: Any, field_name: str) -> int:
    """Parse one positive integer field."""
    if not isinstance(value, int) or isinstance(value, bool) or value < 1:
        raise SplitConfirmedBoundariesError(
            f"Invalid positive integer field: {field_name}"
        )
    return value


def validate_boundaries(boundaries: dict[str, Any]) -> list[dict[str, Any]]:
    """Validate top-level permanent boundary schema and return results."""
    if boundaries.get("schema_version") != BOUNDARY_SCHEMA_VERSION:
        raise SplitConfirmedBoundariesError(
            'document_boundaries.json schema_version must be "1.0".'
        )

    results = boundaries.get("results")
    if not isinstance(results, list):
        raise SplitConfirmedBoundariesError(
            "document_boundaries.json must contain a results list."
        )

    return [
        result
        for result in results
        if isinstance(result, dict)
    ]


def validate_confirmed_result(result: dict[str, Any]) -> tuple[Path, list[dict[str, Any]]]:
    """Validate one confirmed boundary result and return source plus documents."""
    if result.get("boundary_result") != "confirmed_multi_document":
        raise SplitConfirmedBoundariesError(
            "validate_confirmed_result requires confirmed_multi_document."
        )

    source_pdf_value = result.get("source_pdf")
    if not isinstance(source_pdf_value, str) or not source_pdf_value.strip():
        raise SplitConfirmedBoundariesError("Confirmed result lacks source_pdf.")

    source_pdf = Path(source_pdf_value).expanduser().resolve()
    if not source_pdf.exists():
        raise SplitConfirmedBoundariesError(f"Source PDF does not exist: {source_pdf}")
    if source_pdf.suffix.lower() != ".pdf":
        raise SplitConfirmedBoundariesError(f"Source file is not a PDF: {source_pdf}")

    documents = result.get("documents")
    if not isinstance(documents, list):
        raise SplitConfirmedBoundariesError("Confirmed result lacks documents list.")

    document_count_value = result.get("document_count", len(documents))
    document_count = parse_positive_int(document_count_value, "document_count")
    if document_count <= 1 or document_count != len(documents):
        raise SplitConfirmedBoundariesError(
            "Confirmed result document_count must match more than one document."
        )

    total_pages = pdf_page_count(source_pdf)
    expected_start = 1

    for index, document in enumerate(documents, start=1):
        if not isinstance(document, dict):
            raise SplitConfirmedBoundariesError("Document entries must be objects.")

        document_number = parse_positive_int(
            document.get("document_number"),
            "documents[].document_number",
        )
        start_page = parse_positive_int(
            document.get("start_page"),
            "documents[].start_page",
        )
        end_page = parse_positive_int(
            document.get("end_page"),
            "documents[].end_page",
        )
        page_count_value = document.get("page_count", end_page - start_page + 1)
        page_count = parse_positive_int(page_count_value, "documents[].page_count")
        document["page_count"] = page_count

        if document_number != index:
            raise SplitConfirmedBoundariesError(
                "Document numbers must be sequential."
            )
        if start_page != expected_start:
            raise SplitConfirmedBoundariesError(
                "Document page ranges must be ordered and contiguous."
            )
        if end_page < start_page:
            raise SplitConfirmedBoundariesError(
                "Document page ranges must not overlap or invert."
            )
        if page_count != end_page - start_page + 1:
            raise SplitConfirmedBoundariesError(
                "Declared page_count must match source page range."
            )

        expected_start = end_page + 1

    if expected_start - 1 != total_pages:
        raise SplitConfirmedBoundariesError(
            "Final document range must end at source PDF page count."
        )

    return source_pdf, documents


def read_existing_inventory(path: Path) -> tuple[list[dict[str, str]], list[str]]:
    """Read an existing split inventory if present."""
    if not path.exists():
        return [], []

    with path.open("r", encoding="utf-8", newline="") as input_file:
        reader = csv.DictReader(input_file)
        rows = [
            {key: value or "" for key, value in row.items()}
            for row in reader
        ]
        return rows, list(reader.fieldnames or [])


def inventory_key(row: dict[str, str]) -> tuple[str, str]:
    """Return the stable logical-source key for a split row."""
    return (
        row.get("logical_source_path", ""),
        row.get("source_page_range", ""),
    )


def next_split_id(
    *,
    used_ids: set[str],
) -> str:
    """Return the next deterministic temporary Stage-1 split file ID."""
    counter = 1
    while True:
        candidate = f"SPLIT-{counter:06d}"
        if candidate not in used_ids:
            used_ids.add(candidate)
            return candidate
        counter += 1


def validate_target_folder(target_folder: Path) -> Path:
    """Return a resolved ordinary target folder for Stage-1 splitting."""
    target = target_folder.expanduser().resolve()

    if not target.exists():
        raise SplitConfirmedBoundariesError(
            f"Target folder does not exist: {target}"
        )

    if not target.is_dir():
        raise SplitConfirmedBoundariesError(
            f"Target path is not a directory: {target}"
        )

    return target


def csv_text(
    *,
    rows: list[dict[str, str]],
    fieldnames: list[str],
) -> str:
    """Return canonical CSV text for comparison and writing."""
    output = io.StringIO()
    writer = csv.DictWriter(output, fieldnames=fieldnames, lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)
    return output.getvalue()


def write_text_atomic(path: Path, text: str) -> None:
    """Write text atomically in the target directory."""
    path.parent.mkdir(parents=True, exist_ok=True)
    with NamedTemporaryFile(
        "w",
        encoding="utf-8",
        newline="",
        dir=path.parent,
        delete=False,
    ) as output:
        temporary_path = Path(output.name)
        output.write(text)

    temporary_path.replace(path)


def backup_existing_inventory(
    *,
    inventory_path: Path,
    history_path: Path,
) -> Path:
    """Create one timestamped split-inventory backup."""
    history_path.mkdir(parents=True, exist_ok=True)
    timestamp = datetime.now(UTC).strftime("%Y%m%dT%H%M%S%fZ")
    backup_path = history_path / f"split_inventory_backup_{timestamp}.csv"
    backup_path.write_bytes(inventory_path.read_bytes())
    return backup_path


def validate_existing_split_pdf(
    *,
    output_path: Path,
    expected_page_count: int,
    logical_source_path: str,
    source_page_range: str,
    existing_row: dict[str, str] | None,
) -> None:
    """Validate an existing deterministic split PDF can be reused."""
    actual_page_count = pdf_page_count(output_path)
    if actual_page_count != expected_page_count:
        raise SplitConfirmedBoundariesError(
            f"Existing split PDF conflicts with expected page count: {output_path}"
        )

    if existing_row is None:
        return

    if (
        existing_row.get("logical_source_path") != logical_source_path
        or existing_row.get("source_page_range") != source_page_range
        or existing_row.get("page_count") != str(expected_page_count)
    ):
        raise SplitConfirmedBoundariesError(
            f"Existing split inventory row conflicts: {output_path}"
        )


def create_split_pdf_atomically(
    *,
    source_pdf: Path,
    start_page: int,
    end_page: int,
    output_path: Path,
    expected_page_count: int,
) -> None:
    """Create one split PDF through a validated temporary file."""
    output_path.parent.mkdir(parents=True, exist_ok=True)
    temporary_path = output_path.with_name(
        f".{output_path.stem}.tmp-{datetime.now(UTC).timestamp():.6f}.pdf"
    )

    try:
        write_pdf_page_range(
            source_pdf=source_pdf,
            start_page=start_page,
            end_page=end_page,
            output_path=temporary_path,
        )
        if pdf_page_count(temporary_path) != expected_page_count:
            raise SplitConfirmedBoundariesError(
                f"Temporary split PDF failed page-count validation: {output_path}"
            )
        temporary_path.replace(output_path)
    except Exception:
        if temporary_path.exists():
            temporary_path.unlink()
        raise


def split_confirmed_document_boundaries(
    target_folder: Path,
    *,
    boundaries_path: Path | None = None,
    split_folder: Path | None = None,
) -> dict[str, object]:
    """Split confirmed multi-document boundary results into logical PDFs."""
    target = validate_target_folder(target_folder)
    boundaries = (
        boundaries_path.expanduser().resolve()
        if boundaries_path is not None
        else target / "_orsi" / "folder_knowledge" / "document_boundaries.json"
    )
    output_folder = (
        split_folder.expanduser().resolve()
        if split_folder is not None
        else target / "split_documents"
    )
    inventory_path = output_folder / "inventory.csv"
    history_path = output_folder / "_history"
    boundary_results = validate_boundaries(read_json_object(boundaries))
    existing_rows, existing_fieldnames = read_existing_inventory(inventory_path)
    existing_by_key = {
        inventory_key(row): row
        for row in existing_rows
    }
    existing_by_path = {
        row.get("current_path", ""): row
        for row in existing_rows
        if row.get("current_path")
    }
    used_ids = {
        row.get("split_file_id", "")
        for row in existing_rows
        if row.get("split_file_id")
    }

    rows: list[dict[str, str]] = []
    confirmed_sources = 0
    source_paths_split: set[str] = set()
    split_files_created = 0
    split_files_reused = 0
    single_document_skipped = 0
    uncertain_skipped = 0
    conflicts: list[str] = []
    created_at = utc_now_iso()

    output_folder.mkdir(parents=True, exist_ok=True)

    for result in boundary_results:
        boundary_result = result.get("boundary_result")

        if boundary_result == "single_document":
            single_document_skipped += 1
            continue
        if boundary_result == "uncertain":
            uncertain_skipped += 1
            continue
        if boundary_result != "confirmed_multi_document":
            continue

        confirmed_sources += 1
        source_pdf, documents = validate_confirmed_result(result)
        source_paths_split.add(str(source_pdf))

        for document in documents:
            document_number = int(document["document_number"])
            start_page = int(document["start_page"])
            end_page = int(document["end_page"])
            expected_page_count = int(document["page_count"])
            source_page_range = f"{start_page}-{end_page}"
            output_path = (
                output_folder
                / f"{source_pdf.stem}_unit_{document_number:02d}.pdf"
            )
            key = (str(source_pdf), source_page_range)
            existing_row = existing_by_key.get(key)
            existing_path_row = existing_by_path.get(str(output_path))

            try:
                if output_path.exists():
                    validate_existing_split_pdf(
                        output_path=output_path,
                        expected_page_count=expected_page_count,
                        logical_source_path=str(source_pdf),
                        source_page_range=source_page_range,
                        existing_row=existing_path_row,
                    )
                    split_files_reused += 1
                else:
                    create_split_pdf_atomically(
                        source_pdf=source_pdf,
                        start_page=start_page,
                        end_page=end_page,
                        output_path=output_path,
                        expected_page_count=expected_page_count,
                    )
                    split_files_created += 1
            except Exception as error:
                conflicts.append(str(error))
                raise

            row = {
                "split_file_id": (
                    existing_row.get("split_file_id", "")
                    if existing_row is not None
                    else next_split_id(used_ids=used_ids)
                ),
                "current_path": str(output_path),
                "original_filename": source_pdf.name,
                "logical_source_path": str(source_pdf),
                "source_page_range": source_page_range,
                "source_document_number": str(document_number),
                "file_type": "PDF",
                "size_bytes": str(output_path.stat().st_size),
                "page_count": str(expected_page_count),
                "issuer": str(document.get("issuer", result.get("issuer", ""))),
                "document_type": str(
                    document.get("document_type")
                    or document.get("suspected_document_type")
                    or ""
                ),
                "canonical_document_type": str(
                    document.get("canonical_document_type", "")
                ),
                "boundary_confidence": str(
                    document.get("confidence", result.get("confidence", ""))
                ),
                "boundary_method": str(document.get("boundary_method", "stage1")),
                "created_at": (
                    existing_row.get("created_at", "")
                    if existing_row is not None
                    and existing_row.get("created_at")
                    else created_at
                ),
            }
            rows.append(row)

    rows.sort(
        key=lambda row: (
            row["logical_source_path"],
            int(row["source_page_range"].split("-", 1)[0]),
        )
    )

    fieldnames = [
        *SPLIT_INVENTORY_COLUMNS,
        *[
            fieldname
            for fieldname in existing_fieldnames
            if fieldname not in SPLIT_INVENTORY_COLUMNS
        ],
    ]
    canonical_csv = csv_text(rows=rows, fieldnames=fieldnames)
    backup_path = None
    inventory_changed = True

    if inventory_path.exists():
        current_csv = inventory_path.read_text(encoding="utf-8")
        inventory_changed = current_csv != canonical_csv
        if inventory_changed:
            backup_path = backup_existing_inventory(
                inventory_path=inventory_path,
                history_path=history_path,
            )

    if inventory_changed:
        write_text_atomic(inventory_path, canonical_csv)

    return {
        "target_folder": str(target),
        "boundaries_path": str(boundaries),
        "split_folder": str(output_folder),
        "inventory_path": str(inventory_path),
        "confirmed_sources": confirmed_sources,
        "sources_split": len(source_paths_split),
        "split_files_created": split_files_created,
        "split_files_reused": split_files_reused,
        "single_document_skipped": single_document_skipped,
        "uncertain_skipped": uncertain_skipped,
        "inventory_rows": len(rows),
        "inventory_changed": inventory_changed,
        "backup_path": str(backup_path) if backup_path is not None else None,
        "conflicts": conflicts,
    }
