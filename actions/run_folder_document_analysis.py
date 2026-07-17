"""Run model-gated folder analysis from saved PDF page evidence."""

from __future__ import annotations

import argparse
import json
import re
from pathlib import Path
from typing import Any

from actions.initialize_folder_knowledge_storage import (
    initialize_folder_knowledge_storage,
    validate_target_folder,
)
from actions.format_folder_analysis_report import build_folder_analysis_report
from shared.ai import (
    RetryPolicy,
    default_managed_folder_ai_job_path,
    generate_text,
    run_ai_job,
)
from shared.ai.prompts import build_folder_document_analysis_prompt


TASK_GROUP = "stage1_folder_analysis"
FOLDER_ANALYSIS_JOB_NAME = "folder_analysis"
FOLDER_ANALYSIS_RETRY_POLICY = RetryPolicy(
    interval_seconds=300,
    max_attempts=24,
    max_duration_seconds=7200,
)
HUMAN_MARKER = "HUMAN_REPORT"
JSON_MARKER = "JSON_RESULT"
FILE_LINE_PATTERN = re.compile(r"^FILE:\s*(.+?)\s*$")
PAGE_COUNT_LINE_PATTERN = re.compile(r"^PAGE COUNT:\s*(.+?)\s*$")


class FolderDocumentAnalysisError(RuntimeError):
    """Raised for safe folder-document analysis failures."""


def default_evidence_path(target_folder: Path) -> Path:
    """Return the default saved page-evidence path."""
    return (
        target_folder.expanduser().resolve()
        / "_orsi"
        / "folder_knowledge"
        / "pdf_page_evidence.txt"
    )


def default_report_output_path(target_folder: Path) -> Path:
    """Return the default human folder report path."""
    return target_folder.expanduser().resolve() / "_orsi" / "folder_report.txt"


def default_json_output_path(target_folder: Path) -> Path:
    """Return the default machine folder-analysis JSON path."""
    return (
        target_folder.expanduser().resolve()
        / "_orsi"
        / "folder_knowledge"
        / "folder_analysis_result.json"
    )


def read_evidence_text(path: Path) -> str:
    """Read non-empty UTF-8 evidence text from disk."""
    try:
        evidence_text = path.read_text(
            encoding="utf-8",
        )
    except FileNotFoundError as error:
        raise FolderDocumentAnalysisError(
            f"Evidence file does not exist: {path}"
        ) from error

    if not evidence_text.strip():
        raise FolderDocumentAnalysisError(
            "Evidence input is empty."
        )

    return evidence_text


def parse_input_page_counts(evidence_text: str) -> dict[str, int]:
    """Extract source PDF page counts from plain-text evidence."""
    page_counts: dict[str, int] = {}
    current_filename: str | None = None

    for line_number, line in enumerate(
        evidence_text.splitlines(),
        start=1,
    ):
        file_match = FILE_LINE_PATTERN.match(line)

        if file_match:
            if current_filename is not None:
                raise FolderDocumentAnalysisError(
                    f"Missing PAGE COUNT for evidence file: {current_filename}"
                )

            current_filename = file_match.group(1)

            if current_filename in page_counts:
                raise FolderDocumentAnalysisError(
                    f"Duplicate filename in evidence: {current_filename}"
                )

            continue

        page_count_match = PAGE_COUNT_LINE_PATTERN.match(line)

        if not page_count_match:
            continue

        if current_filename is None:
            raise FolderDocumentAnalysisError(
                f"PAGE COUNT appears before FILE on evidence line {line_number}."
            )

        raw_page_count = page_count_match.group(1)

        if not raw_page_count.isdecimal():
            raise FolderDocumentAnalysisError(
                f"Malformed PAGE COUNT for evidence file: {current_filename}"
            )

        page_count = int(raw_page_count)

        if page_count < 1:
            raise FolderDocumentAnalysisError(
                f"Malformed PAGE COUNT for evidence file: {current_filename}"
            )

        page_counts[current_filename] = page_count
        current_filename = None

    if current_filename is not None:
        raise FolderDocumentAnalysisError(
            f"Missing PAGE COUNT for evidence file: {current_filename}"
        )

    if not page_counts:
        raise FolderDocumentAnalysisError(
            "No FILE/PAGE COUNT evidence blocks were found."
        )

    return page_counts


def strip_surrounding_json_fence(value: str) -> str:
    """Remove only a surrounding Markdown fence from JSON text."""
    text = value.strip()

    if not text.startswith("```"):
        return text

    lines = text.splitlines()

    if lines and lines[0].startswith("```"):
        lines = lines[1:]

    if lines and lines[-1].strip() == "```":
        lines = lines[:-1]

    return "\n".join(lines).strip()


def split_response_sections(response_text: str) -> tuple[str, str]:
    """Split Gemini response into human report and JSON sections."""
    human_index = response_text.find(HUMAN_MARKER)
    json_index = response_text.find(JSON_MARKER)

    if human_index < 0 or json_index < 0:
        raise FolderDocumentAnalysisError(
            "Gemini response is missing required section markers."
        )

    if json_index <= human_index:
        raise FolderDocumentAnalysisError(
            "Gemini response section markers are in the wrong order."
        )

    human_start = human_index + len(HUMAN_MARKER)
    json_start = json_index + len(JSON_MARKER)
    human_report = response_text[human_start:json_index].strip()
    json_text = response_text[json_start:].strip()

    if not human_report:
        raise FolderDocumentAnalysisError(
            "Gemini HUMAN_REPORT section is empty."
        )

    if not json_text:
        raise FolderDocumentAnalysisError(
            "Gemini JSON_RESULT section is empty."
        )

    return human_report, json_text


def parse_json_section(json_text: str) -> dict[str, Any]:
    """Parse the JSON_RESULT section."""
    cleaned = strip_surrounding_json_fence(json_text)

    try:
        parsed = json.loads(cleaned)
    except json.JSONDecodeError as error:
        raise FolderDocumentAnalysisError(
            "Gemini JSON_RESULT section is not valid JSON."
        ) from error

    if not isinstance(parsed, dict):
        raise FolderDocumentAnalysisError(
            "Gemini JSON_RESULT must be a JSON object."
        )

    return parsed


def require_string(value: Any, field_name: str) -> None:
    """Require a value to be a string."""
    if not isinstance(value, str):
        raise FolderDocumentAnalysisError(
            f"JSON field must be a string: {field_name}"
        )


def require_positive_int(value: Any, field_name: str) -> int:
    """Require a value to be a positive integer."""
    if (
        not isinstance(value, int)
        or isinstance(value, bool)
        or value < 1
    ):
        raise FolderDocumentAnalysisError(
            f"JSON field must be a positive integer: {field_name}"
        )

    return value


def require_string_list(value: Any, field_name: str) -> None:
    """Require a value to be a list of strings."""
    if not isinstance(value, list) or not all(
        isinstance(item, str)
        for item in value
    ):
        raise FolderDocumentAnalysisError(
            f"JSON field must be a list of strings: {field_name}"
        )


def validate_document_type_entry(value: Any) -> None:
    """Validate one possible document-type entry."""
    if not isinstance(value, dict):
        raise FolderDocumentAnalysisError(
            "Each possible_document_types entry must be an object."
        )

    require_string(
        value.get("document_type"),
        "possible_document_types[].document_type",
    )
    primary_recognition_term = value.get("primary_recognition_term")
    if primary_recognition_term is None:
        value["primary_recognition_term"] = value.get("document_type", "")
    require_string(
        value.get("primary_recognition_term"),
        "possible_document_types[].primary_recognition_term",
    )
    require_string_list(
        value.get("related_terms"),
        "possible_document_types[].related_terms",
    )


def validate_issuer_entry(value: Any) -> None:
    """Validate one issuer entry."""
    if not isinstance(value, dict):
        raise FolderDocumentAnalysisError(
            "Each issuers entry must be an object."
        )

    require_string(
        value.get("issuer"),
        "issuers[].issuer",
    )
    require_string(
        value.get("issuer_category"),
        "issuers[].issuer_category",
    )

    document_types = value.get("possible_document_types")

    if not isinstance(document_types, list):
        raise FolderDocumentAnalysisError(
            "issuers[].possible_document_types must be a list."
        )

    for item in document_types:
        validate_document_type_entry(item)


def validate_suspected_document(value: Any, page_count: int) -> dict[str, int]:
    """Validate one suspected document unit."""
    if not isinstance(value, dict):
        raise FolderDocumentAnalysisError(
            "Each suspected_documents entry must be an object."
        )

    document_number = require_positive_int(
        value.get("document_number"),
        "suspected_documents[].document_number",
    )
    start_page = require_positive_int(
        value.get("start_page"),
        "suspected_documents[].start_page",
    )
    end_page = require_positive_int(
        value.get("end_page"),
        "suspected_documents[].end_page",
    )

    if end_page < start_page:
        raise FolderDocumentAnalysisError(
            "suspected_documents[].end_page must be >= start_page."
        )

    if end_page > page_count:
        raise FolderDocumentAnalysisError(
            "suspected_documents[].end_page exceeds source file page count."
        )

    require_string(
        value.get("suspected_document_type"),
        "suspected_documents[].suspected_document_type",
    )
    require_string(
        value.get("boundary_reason"),
        "suspected_documents[].boundary_reason",
    )

    return {
        "document_number": document_number,
        "start_page": start_page,
        "end_page": end_page,
    }


def validate_multi_document_entry(
    value: Any,
    source_page_counts: dict[str, int],
) -> str:
    """Validate one suspected multi-document file entry."""
    if not isinstance(value, dict):
        raise FolderDocumentAnalysisError(
            "Each suspected_multi_document_files entry must be an object."
        )

    require_string(
        value.get("filename"),
        "suspected_multi_document_files[].filename",
    )
    filename = value["filename"]

    if filename not in source_page_counts:
        raise FolderDocumentAnalysisError(
            f"Unknown suspected multi-document filename: {filename}"
        )

    require_string(
        value.get("reason"),
        "suspected_multi_document_files[].reason",
    )

    suspected_documents = value.get("suspected_documents")

    if not isinstance(suspected_documents, list):
        raise FolderDocumentAnalysisError(
            "suspected_multi_document_files[].suspected_documents must be a list."
        )

    if len(suspected_documents) < 2:
        raise FolderDocumentAnalysisError(
            "suspected_documents must contain at least two document units."
        )

    page_count = source_page_counts[filename]
    validated_units = [
        validate_suspected_document(item, page_count)
        for item in suspected_documents
    ]
    document_numbers = [
        item["document_number"]
        for item in validated_units
    ]

    if len(set(document_numbers)) != len(document_numbers):
        raise FolderDocumentAnalysisError(
            "suspected_documents[].document_number values must be unique."
        )

    sorted_units = sorted(
        validated_units,
        key=lambda item: item["start_page"],
    )

    if sorted_units[0]["start_page"] != 1:
        raise FolderDocumentAnalysisError(
            "First suspected document unit must start at page 1."
        )

    previous_end = 0

    for unit in sorted_units:
        expected_start = previous_end + 1

        if unit["start_page"] != expected_start:
            if unit["start_page"] <= previous_end:
                raise FolderDocumentAnalysisError(
                    "Suspected document page ranges must not overlap."
                )

            raise FolderDocumentAnalysisError(
                "Suspected document page ranges must not contain gaps."
            )

        previous_end = unit["end_page"]

    if previous_end != page_count:
        raise FolderDocumentAnalysisError(
            "Final suspected document unit must end at the source page count."
        )

    return filename


def validate_json_result(
    value: dict[str, Any],
    source_page_counts: dict[str, int],
) -> dict[str, Any]:
    """Validate the high-level Gemini JSON result structure."""
    required_keys = {
        "folder_report",
        "issuers",
        "suspected_multi_document_files",
    }

    if set(value.keys()) != required_keys:
        raise FolderDocumentAnalysisError(
            "JSON_RESULT must contain exactly the required top-level fields."
        )

    folder_report = value["folder_report"]

    if (
        not isinstance(folder_report, list)
        or len(folder_report) != 3
        or not all(isinstance(item, str) for item in folder_report)
    ):
        raise FolderDocumentAnalysisError(
            "folder_report must be a list of exactly 3 strings."
        )

    issuers = value["issuers"]

    if not isinstance(issuers, list):
        raise FolderDocumentAnalysisError(
            "issuers must be a list."
        )

    for item in issuers:
        validate_issuer_entry(item)

    suspected_files = value["suspected_multi_document_files"]

    if not isinstance(suspected_files, list):
        raise FolderDocumentAnalysisError(
            "suspected_multi_document_files must be a list."
        )

    seen_suspected_filenames: set[str] = set()

    for item in suspected_files:
        filename = validate_multi_document_entry(
            item,
            source_page_counts,
        )

        if filename in seen_suspected_filenames:
            raise FolderDocumentAnalysisError(
                f"Duplicate suspected multi-document filename: {filename}"
            )

        seen_suspected_filenames.add(filename)

    return value


def parse_and_validate_response(
    response_text: str,
    source_page_counts: dict[str, int],
) -> tuple[str, dict[str, Any]]:
    """Parse and validate Gemini's two-section response."""
    human_report, json_text = split_response_sections(response_text)
    json_result = validate_json_result(
        parse_json_section(json_text),
        source_page_counts,
    )
    return human_report, json_result


def write_outputs(
    target_folder: Path,
    report_output_path: Path,
    json_output_path: Path,
    human_report: str,
    json_result: dict[str, Any],
) -> tuple[int, int]:
    """Write both outputs after successful parsing and validation."""
    report_output_path.parent.mkdir(
        parents=True,
        exist_ok=True,
    )
    json_output_path.parent.mkdir(
        parents=True,
        exist_ok=True,
    )

    report_output_path.write_text(
        build_folder_analysis_report(
            json_result,
            target_folder=target_folder,
        ),
        encoding="utf-8",
    )
    json_output_path.write_text(
        json.dumps(
            json_result,
            ensure_ascii=False,
            indent=2,
        )
        + "\n",
        encoding="utf-8",
    )

    return (
        report_output_path.stat().st_size,
        json_output_path.stat().st_size,
    )


def run_folder_document_analysis(
    target_folder: Path,
    *,
    evidence_path: Path | None = None,
    report_output_path: Path | None = None,
    json_output_path: Path | None = None,
) -> dict[str, object]:
    """Run Gemini folder analysis from saved PDF page evidence."""
    folder = validate_target_folder(target_folder)
    initialize_folder_knowledge_storage(folder)
    resolved_evidence_path = (
        evidence_path.expanduser().resolve()
        if evidence_path is not None
        else default_evidence_path(folder)
    )
    resolved_report_output_path = (
        report_output_path.expanduser().resolve()
        if report_output_path is not None
        else default_report_output_path(folder)
    )
    resolved_json_output_path = (
        json_output_path.expanduser().resolve()
        if json_output_path is not None
        else default_json_output_path(folder)
    )
    evidence_text = read_evidence_text(resolved_evidence_path)
    source_page_counts = parse_input_page_counts(evidence_text)
    prompt = build_folder_document_analysis_prompt(evidence_text)
    response_text = run_ai_job(
        job_name=FOLDER_ANALYSIS_JOB_NAME,
        job_callable=lambda: generate_text(
            task_group=TASK_GROUP,
            prompt=prompt,
        ),
        state_path=default_managed_folder_ai_job_path(
            folder,
            FOLDER_ANALYSIS_JOB_NAME,
        ),
        policy=FOLDER_ANALYSIS_RETRY_POLICY,
    )
    human_report, json_result = parse_and_validate_response(
        response_text,
        source_page_counts,
    )
    report_bytes, json_bytes = write_outputs(
        folder,
        resolved_report_output_path,
        resolved_json_output_path,
        human_report,
        json_result,
    )

    return {
        "target_folder": str(folder),
        "evidence_path": str(resolved_evidence_path),
        "report_output_path": str(resolved_report_output_path),
        "json_output_path": str(resolved_json_output_path),
        "suspected_multi_document_files": len(
            json_result["suspected_multi_document_files"]
        ),
        "report_bytes": report_bytes,
        "json_bytes": json_bytes,
    }


def parse_arguments() -> argparse.Namespace:
    """Parse command-line arguments."""
    parser = argparse.ArgumentParser(
        description="Run Orsi folder document analysis from saved evidence."
    )
    parser.add_argument(
        "target_folder",
        type=Path,
        help="Target folder containing _orsi/folder_knowledge evidence.",
    )
    parser.add_argument(
        "--evidence",
        type=Path,
        default=None,
        help="Optional evidence input path.",
    )
    parser.add_argument(
        "--report-output",
        type=Path,
        default=None,
        help="Optional human report output path.",
    )
    parser.add_argument(
        "--json-output",
        type=Path,
        default=None,
        help="Optional machine JSON output path.",
    )
    return parser.parse_args()


def main() -> int:
    """Run the command-line folder document analysis."""
    arguments = parse_arguments()

    try:
        summary = run_folder_document_analysis(
            arguments.target_folder,
            evidence_path=arguments.evidence,
            report_output_path=arguments.report_output,
            json_output_path=arguments.json_output,
        )
    except Exception as error:
        print(f"safe error: {error}")
        return 1

    print(f"target folder: {summary['target_folder']}")
    print(f"evidence input: {summary['evidence_path']}")
    print(f"report output: {summary['report_output_path']}")
    print(f"JSON output: {summary['json_output_path']}")
    print(
        "suspected multi-document files: "
        f"{summary['suspected_multi_document_files']}"
    )
    print(f"report byte size: {summary['report_bytes']}")
    print(f"JSON byte size: {summary['json_bytes']}")
    print("success: folder document analysis outputs saved")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
