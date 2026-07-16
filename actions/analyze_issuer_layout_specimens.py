"""Analyze approved issuer-layout specimens with Gemini."""

from __future__ import annotations

import json
from pathlib import Path
import re
from tempfile import NamedTemporaryFile
from typing import Any

from shared.ai import generate_document
from shared.ai.prompts.issuer_layout_analysis_prompt import (
    build_issuer_layout_analysis_prompt,
)


TASK_GROUP = "issuer_layout_analysis"
HUMAN_MARKER = "HUMAN_REPORT"
JSON_MARKER = "JSON_RESULT"
REQUIRED_LAYOUT_KEYS = {
    "layout_id",
    "issuer",
    "language",
    "review_status",
    "issuer_anchors",
    "page_role_rules",
    "document_type_signatures",
    "document_number_policy",
    "field_extraction_rules",
    "relevant_time_rule",
    "specimens",
    "layout_variations",
}
REQUIRED_ANCHOR_KEYS = {
    "text",
    "match_mode",
    "page_roles",
    "required",
    "weight",
}
REQUIRED_PAGE_ROLE_RULE_KEYS = {
    "all_of",
    "any_of",
    "none_of",
    "minimum_score",
}
REQUIRED_SIGNATURE_KEYS = {
    "document_type",
    "canonical_document_type_hint",
    "page_roles",
    "all_of",
    "any_of",
    "none_of",
    "minimum_score",
}
REQUIRED_FIELD_RULE_KEYS = {
    "field_name",
    "field_role",
    "value_type",
    "page_roles",
    "anchor_labels",
    "anchor_match_mode",
    "value_regex_patterns",
    "search_scope",
    "nearby_required",
    "nearby_optional",
    "exclude_labels",
    "exclude_context",
    "candidate_ranking",
    "normalization",
    "required",
    "confidence_weight",
}
SUPPORTED_MATCH_MODES = {"contains", "exact", "regex"}
SUPPORTED_RANKING = {
    "anchor_same_line",
    "anchor_nearest",
    "first_page",
    "earliest_text_position",
}
SUPPORTED_NORMALIZATION_TYPES = {"date", "identifier", "text"}
SUPPORTED_DOCUMENT_NUMBER_POLICY_STATUSES = {"extract", "not_present"}


class LayoutAnalysisError(RuntimeError):
    """Raised for safe issuer-layout analysis failures."""


def write_text_atomic(path: Path, text: str) -> None:
    """Write text atomically in the target directory."""
    path.parent.mkdir(parents=True, exist_ok=True)

    with NamedTemporaryFile(
        "w",
        encoding="utf-8",
        dir=path.parent,
        delete=False,
    ) as output:
        temporary_path = Path(output.name)
        output.write(text)

    temporary_path.replace(path)


def read_json_object(path: Path) -> dict[str, Any]:
    """Read a UTF-8 JSON object."""
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError as error:
        raise LayoutAnalysisError(
            f"Approved specimens file does not exist: {path}"
        ) from error
    except json.JSONDecodeError as error:
        raise LayoutAnalysisError(
            f"Approved specimens file is not valid JSON: {path}"
        ) from error

    if not isinstance(value, dict):
        raise LayoutAnalysisError(
            "Approved specimens JSON must be an object."
        )

    return value


def require_string(value: Any, field_name: str) -> str:
    """Require a string value."""
    if not isinstance(value, str) or not value.strip():
        raise LayoutAnalysisError(
            f"Required string field missing or empty: {field_name}"
        )

    return value


def require_bool(value: Any, field_name: str) -> None:
    """Require a bool value."""
    if not isinstance(value, bool):
        raise LayoutAnalysisError(
            f"Required boolean field invalid: {field_name}"
        )


def require_list(value: Any, field_name: str) -> list[Any]:
    """Require a list value."""
    if not isinstance(value, list):
        raise LayoutAnalysisError(
            f"Required list field invalid: {field_name}"
        )

    return value


def require_string_list(value: Any, field_name: str) -> None:
    """Require a list of strings."""
    items = require_list(value, field_name)

    if not all(isinstance(item, str) for item in items):
        raise LayoutAnalysisError(
            f"Required string-list field invalid: {field_name}"
        )


def require_positive_number(value: Any, field_name: str) -> None:
    """Require a positive numeric value."""
    if not isinstance(value, (int, float)) or isinstance(value, bool) or value <= 0:
        raise LayoutAnalysisError(
            f"Required positive number invalid: {field_name}"
        )


def require_non_negative_int(value: Any, field_name: str) -> None:
    """Require a non-negative integer."""
    if not isinstance(value, int) or isinstance(value, bool) or value < 0:
        raise LayoutAnalysisError(
            f"Required non-negative integer invalid: {field_name}"
        )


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
    """Split Gemini response into human and JSON sections."""
    human_index = response_text.find(HUMAN_MARKER)
    json_index = response_text.find(JSON_MARKER)

    if human_index < 0 or json_index < 0:
        raise LayoutAnalysisError(
            "Gemini response is missing required section markers."
        )

    if json_index <= human_index:
        raise LayoutAnalysisError(
            "Gemini response section markers are in the wrong order."
        )

    human_report = response_text[
        human_index + len(HUMAN_MARKER):json_index
    ].strip()
    json_text = response_text[json_index + len(JSON_MARKER):].strip()

    if not human_report:
        raise LayoutAnalysisError(
            "Gemini HUMAN_REPORT section is empty."
        )

    if not json_text:
        raise LayoutAnalysisError(
            "Gemini JSON_RESULT section is empty."
        )

    return human_report, json_text


def parse_json_section(json_text: str) -> dict[str, Any]:
    """Parse a JSON_RESULT section."""
    try:
        parsed = json.loads(strip_surrounding_json_fence(json_text))
    except json.JSONDecodeError as error:
        raise LayoutAnalysisError(
            "Gemini JSON_RESULT section is not valid JSON."
        ) from error

    if not isinstance(parsed, dict):
        raise LayoutAnalysisError(
            "Gemini JSON_RESULT must be an object."
        )

    return parsed


def validate_anchor(value: Any) -> None:
    """Validate an issuer anchor entry."""
    if not isinstance(value, dict):
        raise LayoutAnalysisError("issuer_anchors entries must be objects.")

    if set(value.keys()) != REQUIRED_ANCHOR_KEYS:
        raise LayoutAnalysisError(
            "issuer_anchors entries must contain exactly v1.1 fields."
        )

    require_string(value.get("text"), "issuer_anchors[].text")
    match_mode = require_string(value.get("match_mode"), "issuer_anchors[].match_mode")
    if match_mode not in SUPPORTED_MATCH_MODES:
        raise LayoutAnalysisError("issuer_anchors[].match_mode is unsupported.")
    require_string_list(value.get("page_roles"), "issuer_anchors[].page_roles")
    require_bool(value.get("required"), "issuer_anchors[].required")
    require_positive_number(value.get("weight"), "issuer_anchors[].weight")


def validate_page_role_rules(value: Any) -> None:
    """Validate executable page-role rules."""
    if not isinstance(value, dict) or not value:
        raise LayoutAnalysisError("page_role_rules must be a non-empty object.")

    if "first_page" not in value:
        raise LayoutAnalysisError("page_role_rules must define first_page.")

    for role_name, rule in value.items():
        if not isinstance(role_name, str) or not role_name.strip():
            raise LayoutAnalysisError("page_role_rules role names must be strings.")
        if not isinstance(rule, dict):
            raise LayoutAnalysisError("page_role_rules entries must be objects.")
        if set(rule.keys()) != REQUIRED_PAGE_ROLE_RULE_KEYS:
            raise LayoutAnalysisError(
                "page_role_rules entries must contain exactly v1.1 fields."
            )
        require_string_list(rule.get("all_of"), f"page_role_rules.{role_name}.all_of")
        require_string_list(rule.get("any_of"), f"page_role_rules.{role_name}.any_of")
        require_string_list(rule.get("none_of"), f"page_role_rules.{role_name}.none_of")
        minimum_score = rule.get("minimum_score")
        if not isinstance(minimum_score, int) or isinstance(minimum_score, bool):
            raise LayoutAnalysisError(
                f"page_role_rules.{role_name}.minimum_score must be an integer."
            )
        if minimum_score < 0:
            raise LayoutAnalysisError(
                f"page_role_rules.{role_name}.minimum_score must be >= 0."
            )


def validate_document_type_signature(value: Any) -> None:
    """Validate one document-type signature."""
    if not isinstance(value, dict):
        raise LayoutAnalysisError(
            "document_type_signatures entries must be objects."
        )

    if set(value.keys()) != REQUIRED_SIGNATURE_KEYS:
        raise LayoutAnalysisError(
            "document_type_signatures entries must contain exactly v1.1 fields."
        )

    require_string(
        value.get("document_type"),
        "document_type_signatures[].document_type",
    )
    require_string(
        value.get("canonical_document_type_hint"),
        "document_type_signatures[].canonical_document_type_hint",
    )
    require_string_list(
        value.get("page_roles"),
        "document_type_signatures[].page_roles",
    )
    require_string_list(
        value.get("all_of"),
        "document_type_signatures[].all_of",
    )
    require_string_list(
        value.get("any_of"),
        "document_type_signatures[].any_of",
    )
    require_string_list(
        value.get("none_of"),
        "document_type_signatures[].none_of",
    )
    minimum_score = value.get("minimum_score")
    if not isinstance(minimum_score, int) or isinstance(minimum_score, bool):
        raise LayoutAnalysisError(
            "document_type_signatures[].minimum_score must be an integer."
        )


def validate_search_scope(value: Any) -> None:
    """Validate one field-rule search scope."""
    if not isinstance(value, dict):
        raise LayoutAnalysisError("search_scope must be an object.")
    if not isinstance(value.get("same_line"), bool):
        raise LayoutAnalysisError("search_scope.same_line must be boolean.")
    require_non_negative_int(value.get("following_lines"), "search_scope.following_lines")
    require_non_negative_int(value.get("preceding_lines"), "search_scope.preceding_lines")


def validate_normalization(value: Any) -> None:
    """Validate one field-rule normalization block."""
    if not isinstance(value, dict):
        raise LayoutAnalysisError("normalization must be an object.")
    normalization_type = require_string(value.get("type"), "normalization.type")
    if normalization_type not in SUPPORTED_NORMALIZATION_TYPES:
        raise LayoutAnalysisError(
            f"Unsupported normalization type: {normalization_type}"
        )


def validate_field_rule(value: Any) -> tuple[str, str]:
    """Validate one executable field rule and return name and role."""
    if not isinstance(value, dict):
        raise LayoutAnalysisError(
            "field_extraction_rules entries must be objects."
        )

    if set(value.keys()) != REQUIRED_FIELD_RULE_KEYS:
        raise LayoutAnalysisError(
            "field_extraction_rules entries must contain exactly v1.1 fields."
        )

    field_name = require_string(
        value.get("field_name"),
        "field_extraction_rules[].field_name",
    )
    field_role = require_string(
        value.get("field_role"),
        "field_extraction_rules[].field_role",
    )
    require_string(value.get("value_type"), "field_extraction_rules[].value_type")
    require_string_list(
        value.get("page_roles"),
        "field_extraction_rules[].page_roles",
    )
    require_string_list(
        value.get("anchor_labels"),
        "field_extraction_rules[].anchor_labels",
    )
    match_mode = require_string(
        value.get("anchor_match_mode"),
        "field_extraction_rules[].anchor_match_mode",
    )
    if match_mode not in SUPPORTED_MATCH_MODES:
        raise LayoutAnalysisError("field_extraction_rules[].anchor_match_mode unsupported.")

    require_string_list(
        value.get("value_regex_patterns"),
        "field_extraction_rules[].value_regex_patterns",
    )
    for pattern in value["value_regex_patterns"]:
        try:
            compiled = re.compile(pattern)
        except re.error as error:
            raise LayoutAnalysisError(
                f"field_extraction_rules[].value_regex_patterns invalid: {pattern}"
            ) from error
        if "value" not in compiled.groupindex:
            raise LayoutAnalysisError(
                "field_extraction_rules regex must contain named group value."
            )

    validate_search_scope(value.get("search_scope"))
    require_string_list(
        value.get("nearby_required"),
        "field_extraction_rules[].nearby_required",
    )
    require_string_list(
        value.get("nearby_optional"),
        "field_extraction_rules[].nearby_optional",
    )
    require_string_list(
        value.get("exclude_labels"),
        "field_extraction_rules[].exclude_labels",
    )
    require_string_list(
        value.get("exclude_context"),
        "field_extraction_rules[].exclude_context",
    )
    require_string_list(
        value.get("candidate_ranking"),
        "field_extraction_rules[].candidate_ranking",
    )
    for ranking in value["candidate_ranking"]:
        if ranking not in SUPPORTED_RANKING:
            raise LayoutAnalysisError(f"Unsupported candidate ranking: {ranking}")
    validate_normalization(value.get("normalization"))
    require_bool(value.get("required"), "field_extraction_rules[].required")
    require_positive_number(
        value.get("confidence_weight"),
        "field_extraction_rules[].confidence_weight",
    )
    return field_name, field_role


def validate_relevant_time_rule(value: Any, field_roles: list[str]) -> None:
    """Validate relevant-time selection rule."""
    if not isinstance(value, dict):
        raise LayoutAnalysisError("relevant_time_rule must be an object.")
    if set(value.keys()) != {
        "preferred_field_role",
        "fallback_field_roles",
        "output_precision",
        "filename_format",
    }:
        raise LayoutAnalysisError(
            "relevant_time_rule must contain exactly v1.1 fields."
        )
    preferred = require_string(
        value.get("preferred_field_role"),
        "relevant_time_rule.preferred_field_role",
    )
    require_string_list(
        value.get("fallback_field_roles"),
        "relevant_time_rule.fallback_field_roles",
    )
    precision = require_string(
        value.get("output_precision"),
        "relevant_time_rule.output_precision",
    )
    if precision not in {"day", "month", "year"}:
        raise LayoutAnalysisError("relevant_time_rule.output_precision unsupported.")
    require_string(value.get("filename_format"), "relevant_time_rule.filename_format")
    known_roles = {preferred, *value["fallback_field_roles"]}
    if not known_roles.intersection(set(field_roles)):
        raise LayoutAnalysisError(
            "relevant_time_rule must reference at least one field role."
        )


def validate_document_number_policy(
    value: Any,
    *,
    document_number_rule_count: int,
) -> None:
    """Validate layout-level document-number policy."""
    if not isinstance(value, dict):
        raise LayoutAnalysisError("document_number_policy must be an object.")

    if set(value.keys()) != {"status", "notes"}:
        raise LayoutAnalysisError(
            "document_number_policy must contain status and notes."
        )

    status = require_string(
        value.get("status"),
        "document_number_policy.status",
    )
    if status not in SUPPORTED_DOCUMENT_NUMBER_POLICY_STATUSES:
        raise LayoutAnalysisError(
            "document_number_policy.status must be extract or not_present."
        )

    notes = value.get("notes")
    if not isinstance(notes, str):
        raise LayoutAnalysisError("document_number_policy.notes must be a string.")

    if status == "extract" and document_number_rule_count != 1:
        raise LayoutAnalysisError(
            "document_number_policy extract requires exactly one document_number rule."
        )

    if status == "not_present" and document_number_rule_count != 0:
        raise LayoutAnalysisError(
            "document_number_policy not_present requires zero document_number rules."
        )


def validate_specimen(value: Any, expected_filename: str) -> None:
    """Validate one specimen entry."""
    if not isinstance(value, dict):
        raise LayoutAnalysisError("specimens entries must be objects.")

    filename = require_string(value.get("filename"), "specimens[].filename")

    if filename != expected_filename:
        raise LayoutAnalysisError(
            "Gemini specimen filename does not match approved specimen."
        )

    page_count = value.get("page_count")

    if not isinstance(page_count, int) or isinstance(page_count, bool):
        raise LayoutAnalysisError(
            "specimens[].page_count must be a positive integer."
        )

    if page_count < 1:
        raise LayoutAnalysisError(
            "specimens[].page_count must be a positive integer."
        )


def validate_layout(
    value: Any,
    *,
    expected_issuer: str,
    expected_filename: str,
) -> dict[str, Any]:
    """Validate one issuer layout object."""
    if not isinstance(value, dict):
        raise LayoutAnalysisError("issuer_layouts entries must be objects.")

    if set(value.keys()) != REQUIRED_LAYOUT_KEYS:
        raise LayoutAnalysisError(
            "issuer_layouts entries must contain exactly v1 fields."
        )

    issuer = require_string(value.get("issuer"), "issuer_layouts[].issuer")

    if issuer != expected_issuer:
        raise LayoutAnalysisError(
            "Gemini issuer does not match approved issuer exactly."
        )

    require_string(value.get("layout_id"), "issuer_layouts[].layout_id")
    require_string(value.get("language"), "issuer_layouts[].language")
    review_status = require_string(
        value.get("review_status"),
        "issuer_layouts[].review_status",
    )

    if review_status != "candidate":
        raise LayoutAnalysisError(
            'issuer_layouts[].review_status must be "candidate".'
        )

    anchors = require_list(value.get("issuer_anchors"), "issuer_anchors")
    for anchor in anchors:
        validate_anchor(anchor)

    validate_page_role_rules(value.get("page_role_rules"))

    signatures = require_list(
        value.get("document_type_signatures"),
        "document_type_signatures",
    )
    for signature in signatures:
        validate_document_type_signature(signature)

    fields = require_list(
        value.get("field_extraction_rules"),
        "field_extraction_rules",
    )
    field_pairs = [
        validate_field_rule(field)
        for field in fields
    ]
    field_names = [field_name for field_name, _field_role in field_pairs]
    field_roles = [field_role for _field_name, field_role in field_pairs]

    if len(set(field_names)) != len(field_names):
        raise LayoutAnalysisError(
            "field_extraction_rules field_name values must be unique."
        )

    if field_names.count("document_issue_date") != 1:
        raise LayoutAnalysisError(
            "Exactly one document_issue_date field is required."
        )

    document_number_count = field_names.count("document_number")
    if document_number_count > 1:
        raise LayoutAnalysisError(
            "At most one document_number field is allowed."
        )

    validate_document_number_policy(
        value.get("document_number_policy"),
        document_number_rule_count=document_number_count,
    )

    validate_relevant_time_rule(value.get("relevant_time_rule"), field_roles)

    require_list(value.get("layout_variations"), "layout_variations")

    specimens = require_list(value.get("specimens"), "specimens")

    if not specimens:
        raise LayoutAnalysisError("At least one specimen is required.")

    for specimen in specimens:
        validate_specimen(specimen, expected_filename)

    return value


def validate_single_result(
    value: dict[str, Any],
    *,
    expected_issuer: str,
    expected_filename: str,
) -> dict[str, Any]:
    """Validate one Gemini JSON_RESULT object."""
    if set(value.keys()) != {"schema_version", "issuer_layouts"}:
        raise LayoutAnalysisError(
            "Gemini JSON_RESULT must contain schema_version and issuer_layouts."
        )

    if value["schema_version"] != "1.1":
        raise LayoutAnalysisError('schema_version must be "1.1".')

    layouts = require_list(value.get("issuer_layouts"), "issuer_layouts")

    if len(layouts) != 1:
        raise LayoutAnalysisError(
            "Gemini must return exactly one issuer layout per specimen."
        )

    return validate_layout(
        layouts[0],
        expected_issuer=expected_issuer,
        expected_filename=expected_filename,
    )


def parse_and_validate_response(
    response_text: str,
    *,
    expected_issuer: str,
    expected_filename: str,
) -> tuple[str, dict[str, Any]]:
    """Parse and validate Gemini response for one issuer."""
    human_report, json_text = split_response_sections(response_text)
    layout = validate_single_result(
        parse_json_section(json_text),
        expected_issuer=expected_issuer,
        expected_filename=expected_filename,
    )
    return human_report, layout


def resolve_selected_pdf(
    *,
    approved_file_path: Path,
    issuer_entry: dict[str, Any],
) -> Path | None:
    """Resolve selected_file against candidate files."""
    selected = issuer_entry.get("selected_file")

    if selected in (None, ""):
        return None

    if not isinstance(selected, str):
        raise LayoutAnalysisError("selected_file must be a string or null.")

    selected_path = Path(selected).expanduser()

    if selected_path.is_absolute():
        return selected_path.resolve()

    candidates = issuer_entry.get("candidate_files", [])

    if isinstance(candidates, list):
        for candidate in candidates:
            if not isinstance(candidate, dict):
                continue

            candidate_filename = candidate.get("filename")
            candidate_path = candidate.get("path")

            if selected == candidate_filename and isinstance(candidate_path, str):
                return Path(candidate_path).expanduser().resolve()

            if selected == candidate_path and isinstance(candidate_path, str):
                return Path(candidate_path).expanduser().resolve()

    return (approved_file_path.parent / selected).resolve()


def approved_issuer_entries(
    approved_specimens: dict[str, Any],
) -> list[dict[str, Any]]:
    """Return approved issuer entries with selected specimens."""
    issuers = approved_specimens.get("issuers")

    if not isinstance(issuers, list):
        raise LayoutAnalysisError(
            "Approved specimens JSON must contain an issuers list."
        )

    selected_entries = [
        issuer
        for issuer in issuers
        if isinstance(issuer, dict)
        and issuer.get("selected_file") not in (None, "")
    ]

    if not selected_entries:
        raise LayoutAnalysisError(
            "No approved issuer specimens were selected."
        )

    return selected_entries


def validate_pdf_path(path: Path) -> Path:
    """Validate that an approved specimen path is an existing PDF."""
    resolved = path.expanduser().resolve()

    if not resolved.exists():
        raise LayoutAnalysisError(
            f"Approved specimen PDF does not exist: {resolved.name}"
        )

    if not resolved.is_file():
        raise LayoutAnalysisError(
            f"Approved specimen path is not a file: {resolved.name}"
        )

    if resolved.suffix.lower() != ".pdf":
        raise LayoutAnalysisError(
            f"Approved specimen is not a PDF: {resolved.name}"
        )

    return resolved


def analyze_issuer_layout_specimens(
    approved_specimens_json: Path,
    *,
    report_output: Path,
    json_output: Path,
) -> dict[str, Any]:
    """Analyze approved issuer specimens and write combined outputs."""
    approved_path = approved_specimens_json.expanduser().resolve()
    approved_specimens = read_json_object(approved_path)
    selected_entries = approved_issuer_entries(approved_specimens)
    human_reports: list[str] = []
    layouts: list[dict[str, Any]] = []

    for issuer_entry in selected_entries:
        issuer = require_string(issuer_entry.get("issuer"), "issuers[].issuer")
        pdf_path = resolve_selected_pdf(
            approved_file_path=approved_path,
            issuer_entry=issuer_entry,
        )

        if pdf_path is None:
            continue

        pdf_path = validate_pdf_path(pdf_path)
        prompt = build_issuer_layout_analysis_prompt(
            issuer=issuer,
            specimen_filename=pdf_path.name,
        )
        response_text = generate_document(
            task_group=TASK_GROUP,
            prompt=prompt,
            file_path=pdf_path,
        )
        human_report, layout = parse_and_validate_response(
            response_text,
            expected_issuer=issuer,
            expected_filename=pdf_path.name,
        )
        human_reports.append(f"## {issuer}\n\n{human_report}")
        layouts.append(layout)

    if not layouts:
        raise LayoutAnalysisError(
            "No issuer layouts were generated."
        )

    combined_json = {
        "schema_version": "1.1",
        "generated_from": approved_path.name,
        "issuer_layouts": layouts,
    }
    combined_report = "\n\n".join(human_reports).rstrip() + "\n"
    report_path = report_output.expanduser().resolve()
    json_path = json_output.expanduser().resolve()

    write_text_atomic(report_path, combined_report)
    write_text_atomic(
        json_path,
        json.dumps(combined_json, ensure_ascii=False, indent=2) + "\n",
    )

    return {
        "approved_specimens_path": str(approved_path),
        "report_output_path": str(report_path),
        "json_output_path": str(json_path),
        "issuer_count": len(layouts),
        "approved_input_bytes": approved_path.stat().st_size,
        "report_output_bytes": report_path.stat().st_size,
        "json_output_bytes": json_path.stat().st_size,
    }
