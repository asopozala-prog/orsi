"""Format validated folder-analysis JSON into a readable human report."""

from __future__ import annotations

import argparse
import csv
from collections import Counter
import json
import os
from pathlib import Path
from typing import Any

from actions.build_stage1_runtime_summary import (
    build_stage1_runtime_summary,
)


LARGE_FILE_BYTES = 50 * 1024 * 1024
LARGE_PDF_PAGES = 100


class FolderAnalysisReportError(RuntimeError):
    """Raised when folder-analysis data cannot be formatted safely."""


def default_json_path(target_folder: Path) -> Path:
    """Return the default machine folder-analysis path."""
    return (
        target_folder.expanduser().resolve()
        / "_orsi"
        / "folder_knowledge"
        / "folder_analysis_result.json"
    )


def default_report_path(target_folder: Path) -> Path:
    """Return the default human folder-report path."""
    return (
        target_folder.expanduser().resolve()
        / "_orsi"
        / "folder_report.txt"
    )


def default_inventory_path(target_folder: Path) -> Path:
    """Return the default Stage-1 inventory path."""
    return target_folder.expanduser().resolve() / "_orsi" / "inventory.csv"


def read_analysis_json(path: Path) -> dict[str, Any]:
    """Read validated folder-analysis JSON."""
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError as error:
        raise FolderAnalysisReportError(
            f"Folder-analysis JSON does not exist: {path}"
        ) from error
    except json.JSONDecodeError as error:
        raise FolderAnalysisReportError(
            f"Folder-analysis JSON is invalid: {path}"
        ) from error

    if not isinstance(value, dict):
        raise FolderAnalysisReportError(
            "Folder-analysis JSON must contain an object."
        )

    return value


def require_list(value: Any, field_name: str) -> list[Any]:
    """Require a JSON value to be a list."""
    if not isinstance(value, list):
        raise FolderAnalysisReportError(
            f"Expected a list for JSON field: {field_name}"
        )

    return value


def require_string(value: Any, field_name: str) -> str:
    """Require a non-empty string."""
    if not isinstance(value, str) or not value.strip():
        raise FolderAnalysisReportError(
            f"Expected a non-empty string for JSON field: {field_name}"
        )

    return value.strip()


def read_inventory_rows(path: Path | None) -> tuple[list[dict[str, str]], list[str]]:
    """Read inventory rows when the inventory exists."""
    if path is None or not path.exists():
        return [], []

    with path.open("r", encoding="utf-8", newline="") as input_file:
        reader = csv.DictReader(input_file)
        fieldnames = list(reader.fieldnames or [])
        rows = [
            {field: row.get(field, "") or "" for field in fieldnames}
            for row in reader
        ]

    return rows, fieldnames


def parse_int(value: Any) -> int | None:
    """Parse one non-negative integer metadata value."""
    if isinstance(value, int) and not isinstance(value, bool) and value >= 0:
        return value

    if isinstance(value, str) and value.strip().isdecimal():
        return int(value.strip())

    return None


def human_bytes(value: int) -> str:
    """Format byte counts without exposing file contents."""
    if value >= 1024 * 1024 * 1024:
        return f"{value / (1024 * 1024 * 1024):.2f} GiB"

    if value >= 1024 * 1024:
        return f"{value / (1024 * 1024):.2f} MiB"

    if value >= 1024:
        return f"{value / 1024:.2f} KiB"

    return f"{value} bytes"


def row_filename(row: dict[str, str]) -> str:
    """Return a safe filename for reporting."""
    filename = row.get("original_filename", "").strip()

    if filename:
        return filename

    current_path = row.get("current_path", "").strip()
    return Path(current_path).name if current_path else "(unknown file)"


def is_pdf_row(row: dict[str, str]) -> bool:
    """Return whether an inventory row represents a PDF."""
    file_type = row.get("file_type", "").casefold().strip()

    if file_type == "pdf":
        return True

    return row_filename(row).casefold().endswith(".pdf")


def append_title(lines: list[str]) -> None:
    """Append the report title."""
    lines.extend([
        "ORSI STAGE 1 FOLDER REPORT",
        "===========================",
        "",
    ])


def append_folder_overview(
    lines: list[str],
    *,
    target_folder: Path | None,
    inventory_rows: list[dict[str, str]],
) -> None:
    """Append filesystem and inventory-level folder facts."""
    lines.extend([
        "FOLDER OVERVIEW",
        "===============",
        "",
    ])

    pdf_rows = [row for row in inventory_rows if is_pdf_row(row)]
    total_size = sum(
        size
        for row in inventory_rows
        if (size := parse_int(row.get("size_bytes"))) is not None
    )
    pdf_page_counts = [
        page_count
        for row in pdf_rows
        if (page_count := parse_int(row.get("page_count"))) is not None
    ]

    lines.append(
        f"Target folder: {target_folder if target_folder is not None else 'not provided'}"
    )
    lines.append(f"Total indexed files: {len(inventory_rows)}")
    lines.append(f"PDF count: {len(pdf_rows)}")
    lines.append(f"Other file count: {max(len(inventory_rows) - len(pdf_rows), 0)}")
    lines.append(f"Total folder size: {human_bytes(total_size)}")
    lines.append(
        "Total PDF pages: "
        + (str(sum(pdf_page_counts)) if pdf_page_counts else "not available")
    )
    lines.append("")


def append_file_size_review(
    lines: list[str],
    *,
    inventory_rows: list[dict[str, str]],
) -> None:
    """Append PDF size/page review without document contents."""
    lines.extend([
        "FILE SIZE REVIEW",
        "================",
        "",
    ])

    pdf_rows = [row for row in inventory_rows if is_pdf_row(row)]
    pdfs_with_size = [
        (row, size)
        for row in pdf_rows
        if (size := parse_int(row.get("size_bytes"))) is not None
    ]
    pdfs_with_pages = [
        (row, pages)
        for row in pdf_rows
        if (pages := parse_int(row.get("page_count"))) is not None
    ]

    if not pdf_rows:
        lines.extend([
            "No PDF files were indexed.",
            "",
        ])
        return

    if pdfs_with_size:
        smallest_row, smallest_size = min(
            pdfs_with_size,
            key=lambda item: item[1],
        )
        largest_row, largest_size = max(
            pdfs_with_size,
            key=lambda item: item[1],
        )
        lines.append(
            f"Smallest PDF: {row_filename(smallest_row)} ({human_bytes(smallest_size)})"
        )
        lines.append(f"Largest PDF: {row_filename(largest_row)}")
        lines.append(f"Largest PDF size: {human_bytes(largest_size)}")
    else:
        lines.append("Smallest PDF: not available")
        lines.append("Largest PDF: not available")
        lines.append("Largest PDF size: not available")

    if pdfs_with_pages:
        largest_page_row, largest_page_count = max(
            pdfs_with_pages,
            key=lambda item: item[1],
        )
        lines.append(
            "Largest PDF page count: "
            f"{row_filename(largest_page_row)} ({largest_page_count} pages)"
        )
    else:
        lines.append("Largest PDF page count: not available")

    large_files: list[str] = []

    for row in inventory_rows:
        filename = row_filename(row)
        size = parse_int(row.get("size_bytes"))
        pages = parse_int(row.get("page_count"))
        reasons: list[str] = []

        if size is not None and size > LARGE_FILE_BYTES:
            reasons.append(f"size {human_bytes(size)}")

        if is_pdf_row(row) and pages is not None and pages > LARGE_PDF_PAGES:
            reasons.append(f"{pages} pages")

        if reasons:
            large_files.append(f"- {filename}: {', '.join(reasons)}")

    if large_files:
        lines.append("Unusually large files:")
        lines.extend(large_files)
    else:
        lines.append("Unusually large files: none")

    lines.append("")


def append_folder_summary(
    lines: list[str],
    analysis: dict[str, Any],
) -> None:
    """Append the three-sentence folder summary."""
    lines.extend([
        "FOLDER SUMMARY",
        "==============",
        "",
    ])

    folder_report = require_list(
        analysis.get("folder_report"),
        "folder_report",
    )

    if not folder_report:
        lines.append("No folder summary was provided.")
    else:
        for sentence in folder_report:
            lines.append(
                require_string(
                    sentence,
                    "folder_report[]",
                )
            )

    lines.append("")


def append_issuers(
    lines: list[str],
    analysis: dict[str, Any],
) -> None:
    """Append main issuers and categories."""
    lines.extend([
        "MAIN ISSUERS",
        "============",
        "",
    ])

    issuers = require_list(
        analysis.get("issuers"),
        "issuers",
    )

    if not issuers:
        lines.extend([
            "No issuers were identified.",
            "",
        ])
        return

    for issuer_entry in issuers:
        if not isinstance(issuer_entry, dict):
            raise FolderAnalysisReportError(
                "Each issuers entry must be an object."
            )

        issuer = require_string(
            issuer_entry.get("issuer"),
            "issuers[].issuer",
        )
        category = require_string(
            issuer_entry.get("issuer_category"),
            "issuers[].issuer_category",
        )

        lines.append(f"{issuer}")
        lines.append(f"Category: {category}")
        lines.append("")


def append_possible_document_types(
    lines: list[str],
    analysis: dict[str, Any],
) -> None:
    """Append possible document-type taxonomy."""
    lines.extend([
        "POSSIBLE DOCUMENT TYPES",
        "=======================",
        "",
    ])

    issuers = require_list(
        analysis.get("issuers"),
        "issuers",
    )

    if not issuers:
        lines.extend([
            "No possible document types were identified.",
            "",
        ])
        return

    any_document_types = False

    for issuer_entry in issuers:
        if not isinstance(issuer_entry, dict):
            raise FolderAnalysisReportError(
                "Each issuers entry must be an object."
            )

        issuer = require_string(
            issuer_entry.get("issuer"),
            "issuers[].issuer",
        )
        document_types = require_list(
            issuer_entry.get("possible_document_types"),
            "issuers[].possible_document_types",
        )

        if not document_types:
            continue

        any_document_types = True
        lines.append(issuer)

        for document_type_entry in document_types:
            if not isinstance(document_type_entry, dict):
                raise FolderAnalysisReportError(
                    "Each possible_document_types entry must be an object."
                )

            document_type = require_string(
                document_type_entry.get("document_type"),
                "possible_document_types[].document_type",
            )
            primary_recognition_term = require_string(
                document_type_entry.get(
                    "primary_recognition_term",
                    document_type,
                ),
                "possible_document_types[].primary_recognition_term",
            )
            related_terms = require_list(
                document_type_entry.get("related_terms"),
                "possible_document_types[].related_terms",
            )
            clean_terms = [
                require_string(
                    term,
                    "possible_document_types[].related_terms[]",
                )
                for term in related_terms
            ]

            lines.append(f"- {document_type}")
            lines.append(
                f"  Primary recognition term: {primary_recognition_term}"
            )

            if clean_terms:
                lines.append(
                    "  Related terms: "
                    + ", ".join(clean_terms)
                )
            else:
                lines.append("  Related terms: none")

        lines.append("")

    if not any_document_types:
        lines.extend([
            "No possible document types were identified.",
            "",
        ])


def format_page_range(
    document: dict[str, Any],
) -> str:
    """Return a readable page range for one suspected document unit."""
    start_page = document.get("start_page")
    end_page = document.get("end_page")

    if (
        not isinstance(start_page, int)
        or isinstance(start_page, bool)
        or start_page < 1
    ):
        raise FolderAnalysisReportError(
            "Invalid suspected document start_page."
        )

    if (
        not isinstance(end_page, int)
        or isinstance(end_page, bool)
        or end_page < start_page
    ):
        raise FolderAnalysisReportError(
            "Invalid suspected document end_page."
        )

    if start_page == end_page:
        return f"page {start_page}"

    return f"pages {start_page}-{end_page}"


def append_suspected_multi_document_files(
    lines: list[str],
    analysis: dict[str, Any],
) -> None:
    """Append suspected multi-document files and page partitions."""
    lines.extend([
        "SUSPECTED MULTI-DOCUMENT FILES",
        "================================",
        "",
    ])

    suspected_files = require_list(
        analysis.get("suspected_multi_document_files"),
        "suspected_multi_document_files",
    )

    if not suspected_files:
        lines.extend([
            "No suspected multi-document files were identified.",
            "",
        ])
        return

    lines.append(
        f"Files requiring closer attention: {len(suspected_files)}"
    )
    lines.append("")

    for file_entry in suspected_files:
        if not isinstance(file_entry, dict):
            raise FolderAnalysisReportError(
                "Each suspected file entry must be an object."
            )

        filename = require_string(
            file_entry.get("filename"),
            "suspected_multi_document_files[].filename",
        )
        reason = require_string(
            file_entry.get("reason"),
            "suspected_multi_document_files[].reason",
        )

        lines.append(filename)
        lines.append(f"Reason: {reason}")

        suspected_documents = file_entry.get("suspected_documents")

        if suspected_documents is None:
            lines.append("")
            continue

        documents = require_list(
            suspected_documents,
            "suspected_multi_document_files[].suspected_documents",
        )

        for document in documents:
            if not isinstance(document, dict):
                raise FolderAnalysisReportError(
                    "Each suspected document must be an object."
                )

            document_number = document.get("document_number")

            if (
                not isinstance(document_number, int)
                or isinstance(document_number, bool)
                or document_number < 1
            ):
                raise FolderAnalysisReportError(
                    "Invalid suspected document_number."
                )

            document_type = require_string(
                document.get("suspected_document_type"),
                "suspected_documents[].suspected_document_type",
            )
            boundary_reason = require_string(
                document.get("boundary_reason"),
                "suspected_documents[].boundary_reason",
            )
            page_range = format_page_range(document)

            lines.append(
                f"- Unit {document_number}: "
                f"{document_type} ({page_range})"
            )
            lines.append(
                f"  Boundary evidence: {boundary_reason}"
            )

        lines.append("")


def append_automatic_split_results(
    lines: list[str],
    analysis: dict[str, Any],
    *,
    target_folder: Path | None = None,
) -> None:
    """Append Stage-1 automatic split status when available."""
    lines.extend([
        "AUTOMATIC SPLIT RESULTS",
        "=======================",
        "",
    ])

    if target_folder is not None:
        split_folder = target_folder / "split_documents"
        split_inventory_path = split_folder / "inventory.csv"

        if split_inventory_path.exists():
            split_rows, _fieldnames = read_inventory_rows(split_inventory_path)
            source_files = {
                row.get("logical_source_path", "")
                for row in split_rows
                if row.get("logical_source_path", "")
            }
            lines.append(f"Source files: {len(source_files)}")
            lines.append(f"Split files created: {len(split_rows)}")
            lines.append(f"Output folder: {split_folder}")
            lines.append("")
            return

    boundaries = analysis.get("document_boundaries")

    if not isinstance(boundaries, dict):
        lines.extend([
            "No automatic split results are available.",
            "",
        ])
        return

    results = require_list(boundaries.get("results"), "document_boundaries.results")
    confirmed_sources = [
        item
        for item in results
        if isinstance(item, dict)
        and item.get("boundary_result") == "confirmed_multi_document"
    ]

    lines.append(f"Source files: {len(confirmed_sources)}")
    lines.append("Split files created: not available")
    lines.append("Output folder: not available")
    lines.append("")


def append_inventory_summary(
    lines: list[str],
    analysis: dict[str, Any],
    *,
    inventory_rows: list[dict[str, str]] | None = None,
) -> None:
    """Append enriched inventory summary."""
    lines.extend([
        "INVENTORY SUMMARY",
        "=================",
        "",
    ])

    rows = inventory_rows or []

    if rows:
        issuer_counts = Counter(
            row.get("issuer", "").strip()
            for row in rows
            if row.get("issuer", "").strip()
        )
        document_type_counts = Counter(
            row.get("document_type", "").strip()
            for row in rows
            if row.get("document_type", "").strip()
        )
        total_rows = len(rows)
        enriched_rows = sum(
            1
            for row in rows
            if row.get("extraction_status", "").strip()
            == "folder_knowledge_enriched"
        )
        issuer_identified = sum(
            1 for row in rows if row.get("issuer", "").strip()
        )
        document_type_identified = sum(
            1 for row in rows if row.get("document_type", "").strip()
        )
        canonical_identified = sum(
            1 for row in rows if row.get("canonical_document_type", "").strip()
        )
        filesystem_only_rows = sum(
            1
            for row in rows
            if row.get("extraction_status", "").strip()
            == "filesystem_only"
        )

        lines.append(f"Total rows: {total_rows}")
        lines.append(f"Enriched rows: {enriched_rows}")
        lines.append(f"Issuer identified: {issuer_identified}")
        lines.append(f"Document type identified: {document_type_identified}")
        lines.append(
            f"Canonical document type identified: {canonical_identified}"
        )
        lines.append(f"Filesystem-only rows: {filesystem_only_rows}")
        lines.append(
            "Issuer counts: "
            + counter_summary(issuer_counts)
        )
        lines.append(
            "Document type counts: "
            + counter_summary(document_type_counts)
        )
        lines.append("")
        return

    inventory_summary = analysis.get("inventory_summary")

    if not isinstance(inventory_summary, dict):
        lines.extend([
            "No inventory summary was provided.",
            "",
        ])
        return

    for key in sorted(inventory_summary):
        value = inventory_summary[key]
        if isinstance(value, (str, int, float)) and not isinstance(value, bool):
            lines.append(f"{key}: {value}")

    lines.append("")


def counter_summary(counter: Counter[str]) -> str:
    """Return deterministic counter text."""
    if not counter:
        return "none"

    return "; ".join(
        f"{key}: {counter[key]}"
        for key in sorted(counter, key=str.casefold)
    )


def append_stage1_runtime(
    lines: list[str],
    runtime_summary: dict[str, object] | None,
) -> None:
    """Append safe Stage-1 runtime information."""
    lines.extend([
        "STAGE 1 RUNTIME",
        "===============",
        "",
    ])

    summary = runtime_summary or {
        "started_at": "",
        "completed_at": "",
        "runtime_seconds": 0,
        "runtime_human": "0s",
        "ai_attempt_count": 0,
        "ai_retry_count": 0,
        "ai_final_status": "not_available",
    }

    lines.append(f"Started at: {summary.get('started_at', '') or 'not available'}")
    lines.append(
        f"Completed at: {summary.get('completed_at', '') or 'not available'}"
    )
    lines.append(f"Runtime: {summary.get('runtime_human', '0s')}")
    lines.append(f"AI attempt count: {summary.get('ai_attempt_count', 0)}")
    lines.append(f"AI retry count: {summary.get('ai_retry_count', 0)}")
    lines.append(f"AI final status: {summary.get('ai_final_status', 'not_available')}")

    if "ai_last_error_category" in summary:
        lines.append(
            "AI last error category: "
            f"{summary['ai_last_error_category']}"
        )

    lines.append("")


def append_next_human_decision(lines: list[str]) -> None:
    """Append the next required human decisions."""
    lines.extend([
        "NEXT HUMAN DECISION",
        "===================",
        "",
        "1. Keep unmanaged or Approve Orsi management.",
        "2. Assign a folder code if approving Orsi management.",
        "3. Review layout specimen suggestions.",
        "4. Review unresolved multi-document files if any remain.",
        "",
    ])


def build_folder_analysis_report(
    analysis: dict[str, Any],
    *,
    target_folder: Path | None = None,
    inventory_path: Path | None = None,
    runtime_summary: dict[str, object] | None = None,
) -> str:
    """Build the complete deterministic Stage-1 folder report."""
    lines: list[str] = []
    resolved_inventory_path = inventory_path

    if resolved_inventory_path is None and target_folder is not None:
        resolved_inventory_path = default_inventory_path(target_folder)

    inventory_rows, _fieldnames = read_inventory_rows(resolved_inventory_path)
    resolved_runtime_summary = runtime_summary

    if resolved_runtime_summary is None and target_folder is not None:
        resolved_runtime_summary = build_stage1_runtime_summary(target_folder)

    append_title(lines)
    append_folder_overview(
        lines,
        target_folder=target_folder,
        inventory_rows=inventory_rows,
    )
    append_folder_summary(lines, analysis)
    append_issuers(lines, analysis)
    append_possible_document_types(lines, analysis)
    append_file_size_review(lines, inventory_rows=inventory_rows)
    append_automatic_split_results(
        lines,
        analysis,
        target_folder=target_folder,
    )
    append_suspected_multi_document_files(lines, analysis)
    append_inventory_summary(
        lines,
        analysis,
        inventory_rows=inventory_rows,
    )
    append_stage1_runtime(lines, resolved_runtime_summary)
    append_next_human_decision(lines)

    return "\n".join(lines).rstrip() + "\n"


def write_report_atomically(
    output_path: Path,
    report_text: str,
) -> int:
    """Write the report atomically and return its byte size."""
    output_path.parent.mkdir(
        parents=True,
        exist_ok=True,
    )

    temporary_path = output_path.with_suffix(
        output_path.suffix + ".tmp"
    )

    temporary_path.write_text(
        report_text,
        encoding="utf-8",
    )

    os.replace(
        temporary_path,
        output_path,
    )

    return output_path.stat().st_size


def format_folder_analysis_report(
    target_folder: Path,
    *,
    json_path: Path | None = None,
    report_output_path: Path | None = None,
) -> dict[str, object]:
    """Format saved machine analysis into the human folder report."""
    target = target_folder.expanduser().resolve()

    if not target.exists():
        raise FileNotFoundError(
            f"Target folder does not exist: {target}"
        )

    if not target.is_dir():
        raise NotADirectoryError(
            f"Target path is not a folder: {target}"
        )

    resolved_json_path = (
        json_path.expanduser().resolve()
        if json_path is not None
        else default_json_path(target)
    )
    resolved_report_path = (
        report_output_path.expanduser().resolve()
        if report_output_path is not None
        else default_report_path(target)
    )

    analysis = read_analysis_json(
        resolved_json_path,
    )
    runtime_summary = build_stage1_runtime_summary(target)
    report_text = build_folder_analysis_report(
        analysis,
        target_folder=target,
        inventory_path=default_inventory_path(target),
        runtime_summary=runtime_summary,
    )
    report_bytes = write_report_atomically(
        resolved_report_path,
        report_text,
    )

    return {
        "target_folder": str(target),
        "json_path": str(resolved_json_path),
        "report_output_path": str(resolved_report_path),
        "report_bytes": report_bytes,
        "issuer_count": len(
            require_list(
                analysis.get("issuers"),
                "issuers",
            )
        ),
        "suspected_multi_document_files": len(
            require_list(
                analysis.get("suspected_multi_document_files"),
                "suspected_multi_document_files",
            )
        ),
    }


def parse_arguments() -> argparse.Namespace:
    """Parse command-line arguments."""
    parser = argparse.ArgumentParser(
        description=(
            "Format folder_analysis_result.json into folder_report.txt."
        )
    )
    parser.add_argument(
        "target_folder",
        type=Path,
        help="Target folder containing _orsi folder knowledge.",
    )
    parser.add_argument(
        "--json-input",
        type=Path,
        default=None,
        help="Optional folder-analysis JSON path.",
    )
    parser.add_argument(
        "--report-output",
        type=Path,
        default=None,
        help="Optional human report output path.",
    )
    return parser.parse_args()


def main() -> int:
    """Run the report formatter CLI."""
    arguments = parse_arguments()

    try:
        summary = format_folder_analysis_report(
            arguments.target_folder,
            json_path=arguments.json_input,
            report_output_path=arguments.report_output,
        )
    except Exception as error:
        print(f"safe error: {error}")
        return 1

    print(f"target folder: {summary['target_folder']}")
    print(f"JSON input: {summary['json_path']}")
    print(f"report output: {summary['report_output_path']}")
    print(f"issuer count: {summary['issuer_count']}")
    print(
        "suspected multi-document files: "
        f"{summary['suspected_multi_document_files']}"
    )
    print(f"report byte size: {summary['report_bytes']}")
    print("success: folder analysis report formatted")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
