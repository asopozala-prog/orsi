"""Format validated folder-analysis JSON into a readable human report."""

from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
from typing import Any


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
    """Append issuers and possible document types."""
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

        document_types = require_list(
            issuer_entry.get("possible_document_types"),
            "issuers[].possible_document_types",
        )

        if not document_types:
            lines.append("Possible document types: none")
            lines.append("")
            continue

        lines.append("Possible document types:")

        for document_type_entry in document_types:
            if not isinstance(document_type_entry, dict):
                raise FolderAnalysisReportError(
                    "Each possible_document_types entry must be an object."
                )

            document_type = require_string(
                document_type_entry.get("document_type"),
                "possible_document_types[].document_type",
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

            if clean_terms:
                lines.append(
                    "  Related terms: "
                    + ", ".join(clean_terms)
                )
            else:
                lines.append("  Related terms: none")

        lines.append("")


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


def build_folder_analysis_report(
    analysis: dict[str, Any],
) -> str:
    """Build a deterministic human-readable folder report."""
    lines: list[str] = []

    append_folder_summary(lines, analysis)
    append_issuers(lines, analysis)
    append_suspected_multi_document_files(lines, analysis)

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
    report_text = build_folder_analysis_report(
        analysis,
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