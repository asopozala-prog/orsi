"""Run model-gated issuer document taxonomy generation from folder issuers."""

from __future__ import annotations

import argparse
import json
import unicodedata
from pathlib import Path
from tempfile import NamedTemporaryFile
from typing import Any

from actions.initialize_folder_knowledge_storage import (
    initialize_folder_knowledge_storage,
    validate_target_folder,
)
from shared.ai import (
    RetryPolicy,
    default_managed_folder_ai_job_path,
    generate_text,
    run_ai_job,
)
from shared.ai.prompts import build_issuer_document_taxonomy_prompt


TASK_GROUP = "stage1_issuer_document_taxonomy"
ISSUER_DOCUMENT_TAXONOMY_JOB_NAME = "issuer_document_taxonomy"
ISSUER_DOCUMENT_TAXONOMY_RETRY_POLICY = RetryPolicy(
    interval_seconds=300,
    max_attempts=24,
    max_duration_seconds=7200,
)
SCHEMA_VERSION = "1.0"


class IssuerDocumentTaxonomyError(RuntimeError):
    """Raised for safe issuer-document-taxonomy failures."""


def default_folder_analysis_path(target_folder: Path) -> Path:
    """Return the default Stage-1 folder-analysis JSON path."""
    return (
        target_folder.expanduser().resolve()
        / "_orsi"
        / "folder_knowledge"
        / "folder_analysis_result.json"
    )


def default_taxonomy_output_path(target_folder: Path) -> Path:
    """Return the default issuer-document-taxonomy output path."""
    return (
        target_folder.expanduser().resolve()
        / "_orsi"
        / "folder_knowledge"
        / "issuer_document_taxonomy.json"
    )


def normalize_key(value: str) -> str:
    """Normalize text conservatively for duplicate detection only."""
    normalized = unicodedata.normalize("NFKC", value).casefold()
    return " ".join(normalized.split())


def read_json_object(path: Path) -> dict[str, Any]:
    """Read a UTF-8 JSON object from disk."""
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError as error:
        raise IssuerDocumentTaxonomyError(
            f"Folder analysis file does not exist: {path}"
        ) from error
    except json.JSONDecodeError as error:
        raise IssuerDocumentTaxonomyError(
            "Folder analysis file is not valid JSON."
        ) from error

    if not isinstance(value, dict):
        raise IssuerDocumentTaxonomyError(
            "Folder analysis file must contain a JSON object."
        )

    return value


def extract_issuer_inputs(
    folder_analysis: dict[str, Any],
) -> list[dict[str, str]]:
    """Extract compact issuer/category records from folder analysis."""
    issuers = folder_analysis.get("issuers")

    if not isinstance(issuers, list) or not issuers:
        raise IssuerDocumentTaxonomyError(
            "Folder analysis issuers must be a non-empty list."
        )

    compact: list[dict[str, str]] = []
    seen_names: set[str] = set()

    for index, issuer in enumerate(issuers):
        if not isinstance(issuer, dict):
            raise IssuerDocumentTaxonomyError(
                f"Folder analysis issuers[{index}] must be an object."
            )

        name = issuer.get("issuer")
        category = issuer.get("issuer_category")

        if not isinstance(name, str) or not name.strip():
            raise IssuerDocumentTaxonomyError(
                f"Folder analysis issuers[{index}].issuer must be a non-empty string."
            )

        if not isinstance(category, str) or not category.strip():
            raise IssuerDocumentTaxonomyError(
                "Folder analysis issuers"
                f"[{index}].issuer_category must be a non-empty string."
            )

        clean_name = name.strip()
        clean_category = category.strip()
        key = normalize_key(clean_name)

        if key in seen_names:
            raise IssuerDocumentTaxonomyError(
                f"Duplicate issuer in folder analysis: {clean_name}"
            )

        seen_names.add(key)
        compact.append(
            {
                "issuer": clean_name,
                "issuer_category": clean_category,
            }
        )

    return compact


def parse_taxonomy_response(response_text: str) -> dict[str, Any]:
    """Parse Gemini taxonomy JSON without accepting non-JSON wrappers."""
    try:
        value = json.loads(response_text.strip())
    except json.JSONDecodeError as error:
        raise IssuerDocumentTaxonomyError(
            "Issuer taxonomy response is not valid JSON."
        ) from error

    if not isinstance(value, dict):
        raise IssuerDocumentTaxonomyError(
            "Issuer taxonomy response must be a JSON object."
        )

    return value


def require_non_empty_string(value: Any, field_name: str) -> str:
    """Return a stripped non-empty string field."""
    if not isinstance(value, str) or not value.strip():
        raise IssuerDocumentTaxonomyError(
            f"Issuer taxonomy field must be a non-empty string: {field_name}"
        )

    return value.strip()


def validate_document_type_entries(
    issuer_name: str,
    document_types: Any,
) -> int:
    """Validate document type records for one returned issuer."""
    if not isinstance(document_types, list):
        raise IssuerDocumentTaxonomyError(
            "possible_document_types must be a list."
        )

    seen_document_types: set[str] = set()

    for index, document_type in enumerate(document_types):
        if not isinstance(document_type, dict):
            raise IssuerDocumentTaxonomyError(
                "possible_document_types entries must be objects."
            )

        name = require_non_empty_string(
            document_type.get("document_type"),
            "possible_document_types[].document_type",
        )
        require_non_empty_string(
            document_type.get("primary_recognition_term"),
            "possible_document_types[].primary_recognition_term",
        )
        key = normalize_key(name)

        if key in seen_document_types:
            raise IssuerDocumentTaxonomyError(
                f"Duplicate document_type for issuer {issuer_name}: {name}"
            )

        seen_document_types.add(key)

    return len(document_types)


def validate_taxonomy_result(
    value: dict[str, Any],
    input_issuers: list[dict[str, str]],
) -> dict[str, Any]:
    """Validate the structural issuer-document-taxonomy JSON contract."""
    if value.get("schema_version") != SCHEMA_VERSION:
        raise IssuerDocumentTaxonomyError(
            'Issuer taxonomy schema_version must be "1.0".'
        )

    issuers = value.get("issuers")

    if not isinstance(issuers, list):
        raise IssuerDocumentTaxonomyError(
            "Issuer taxonomy issuers must be a list."
        )

    if len(issuers) != len(input_issuers):
        raise IssuerDocumentTaxonomyError(
            "Issuer taxonomy issuer count does not match input."
        )

    expected_by_key = {
        normalize_key(item["issuer"]): item
        for item in input_issuers
    }
    seen_issuers: set[str] = set()

    for index, issuer in enumerate(issuers):
        if not isinstance(issuer, dict):
            raise IssuerDocumentTaxonomyError(
                f"Issuer taxonomy issuers[{index}] must be an object."
            )

        name = require_non_empty_string(
            issuer.get("issuer"),
            "issuers[].issuer",
        )
        category = require_non_empty_string(
            issuer.get("issuer_category"),
            "issuers[].issuer_category",
        )
        key = normalize_key(name)

        if key in seen_issuers:
            raise IssuerDocumentTaxonomyError(
                f"Duplicate issuer in issuer taxonomy: {name}"
            )

        expected = expected_by_key.get(key)

        if expected is None:
            raise IssuerDocumentTaxonomyError(
                f"Issuer taxonomy returned an unknown issuer: {name}"
            )

        if name != expected["issuer"] or category != expected["issuer_category"]:
            raise IssuerDocumentTaxonomyError(
                f"Issuer taxonomy issuer/category mismatch: {name}"
            )

        validate_document_type_entries(
            name,
            issuer.get("possible_document_types"),
        )
        seen_issuers.add(key)

    if seen_issuers != set(expected_by_key):
        raise IssuerDocumentTaxonomyError(
            "Issuer taxonomy did not return every input issuer exactly once."
        )

    return value


def canonical_json_text(value: dict[str, Any]) -> str:
    """Return deterministic pretty JSON for persisted taxonomy output."""
    return json.dumps(
        value,
        ensure_ascii=False,
        indent=2,
    ) + "\n"


def write_json_atomic_if_changed(path: Path, value: dict[str, Any]) -> bool:
    """Write JSON atomically only when canonical content changed."""
    path.parent.mkdir(parents=True, exist_ok=True)
    new_text = canonical_json_text(value)

    if path.exists() and path.read_text(encoding="utf-8") == new_text:
        return False

    with NamedTemporaryFile(
        "w",
        encoding="utf-8",
        dir=path.parent,
        delete=False,
    ) as output:
        temporary_path = Path(output.name)
        output.write(new_text)

    temporary_path.replace(path)
    return True


def count_document_types(taxonomy_result: dict[str, Any]) -> int:
    """Count document type entries in a validated taxonomy result."""
    issuers = taxonomy_result["issuers"]
    return sum(
        len(issuer["possible_document_types"])
        for issuer in issuers
    )


def run_issuer_document_taxonomy(
    target_folder: Path,
    *,
    folder_analysis_path: Path | None = None,
    output_path: Path | None = None,
) -> dict[str, object]:
    """Run issuer document taxonomy generation from folder-analysis issuers."""
    folder = validate_target_folder(target_folder)
    initialize_folder_knowledge_storage(folder)
    resolved_folder_analysis_path = (
        folder_analysis_path.expanduser().resolve()
        if folder_analysis_path is not None
        else default_folder_analysis_path(folder)
    )
    resolved_output_path = (
        output_path.expanduser().resolve()
        if output_path is not None
        else default_taxonomy_output_path(folder)
    )
    folder_analysis = read_json_object(resolved_folder_analysis_path)
    issuer_inputs = extract_issuer_inputs(folder_analysis)
    prompt = build_issuer_document_taxonomy_prompt(issuer_inputs)
    ai_job_state_path = default_managed_folder_ai_job_path(
        folder,
        ISSUER_DOCUMENT_TAXONOMY_JOB_NAME,
    )
    response_text = run_ai_job(
        job_name=ISSUER_DOCUMENT_TAXONOMY_JOB_NAME,
        job_callable=lambda: generate_text(
            task_group=TASK_GROUP,
            prompt=prompt,
        ),
        state_path=ai_job_state_path,
        policy=ISSUER_DOCUMENT_TAXONOMY_RETRY_POLICY,
    )
    taxonomy_result = validate_taxonomy_result(
        parse_taxonomy_response(response_text),
        issuer_inputs,
    )
    output_changed = write_json_atomic_if_changed(
        resolved_output_path,
        taxonomy_result,
    )

    return {
        "target_folder": str(folder),
        "folder_analysis_path": str(resolved_folder_analysis_path),
        "output_path": str(resolved_output_path),
        "ai_job_state_path": str(ai_job_state_path),
        "issuer_count": len(issuer_inputs),
        "document_type_count": count_document_types(taxonomy_result),
        "output_changed": output_changed,
    }


def parse_arguments() -> argparse.Namespace:
    """Parse command-line arguments."""
    parser = argparse.ArgumentParser(
        description="Run issuer document taxonomy generation."
    )
    parser.add_argument(
        "target_folder",
        type=Path,
        help="Target folder containing folder_analysis_result.json.",
    )
    parser.add_argument(
        "--folder-analysis",
        type=Path,
        default=None,
        help="Optional folder_analysis_result.json input path.",
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=None,
        help="Optional issuer_document_taxonomy.json output path.",
    )
    return parser.parse_args()


def main() -> int:
    """Run the action CLI with safe output only."""
    arguments = parse_arguments()

    try:
        summary = run_issuer_document_taxonomy(
            arguments.target_folder,
            folder_analysis_path=arguments.folder_analysis,
            output_path=arguments.output,
        )
    except Exception as error:
        print(f"safe error: {error}")
        return 1

    print(f"target folder: {summary['target_folder']}")
    print(f"issuer count: {summary['issuer_count']}")
    print(f"document type count: {summary['document_type_count']}")
    print(f"output path: {summary['output_path']}")
    print(f"AI job state path: {summary['ai_job_state_path']}")
    print(f"output changed: {summary['output_changed']}")
    print("success: issuer document taxonomy generated")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
