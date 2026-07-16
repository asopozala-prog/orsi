"""Detect PDF document boundaries by executing issuer layout rules."""

from __future__ import annotations

from dataclasses import dataclass
import json
from pathlib import Path
import re
from types import SimpleNamespace
from typing import Any

from actions.document_library import DocumentLibrary, DocumentLibraryError
from actions.execute_layout_extraction import execute_layout_extraction
from shared.pdf_page_text import read_pdf_pages


BOUNDARY_CONFIDENCE_THRESHOLD = 0.75
ACCEPTED_REVIEW_STATUSES = {"candidate", "reviewed"}
GENERIC_FIRST_PAGE_TERMS = {
    "datum",
    "date",
    "sehr geehrte",
    "hallo",
    "gmbh",
    "ag",
    "bank",
    "versicherung",
    "krankenkasse",
}


@dataclass(frozen=True)
class StartEvidence:
    """Evidence that a page starts a logical document."""

    page_number: int
    confidence: float
    issuer_score: float
    document_type: str
    canonical_document_type: str
    field_values: dict[str, dict[str, object]]
    matched_terms: list[str]
    cautions: list[str]


def _normalize(value: str) -> str:
    return " ".join(value.casefold().split())


def _read_json_object(path: Path) -> dict[str, Any]:
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError as error:
        raise FileNotFoundError(f"Layout knowledge does not exist: {path}") from error
    except json.JSONDecodeError as error:
        raise ValueError(f"Layout knowledge is not valid JSON: {path}") from error

    if not isinstance(value, dict):
        raise ValueError("Layout knowledge must be a JSON object.")
    return value


def _string_list(value: Any) -> list[str]:
    if not isinstance(value, list):
        return []
    return [
        item
        for item in value
        if isinstance(item, str) and item.strip()
    ]


def _unique(values: list[str]) -> list[str]:
    seen: set[str] = set()
    result: list[str] = []
    for value in values:
        normalized = _normalize(value)
        if normalized and normalized not in seen:
            seen.add(normalized)
            result.append(value)
    return result


def _text_matches(
    *,
    text: str,
    pattern: str,
    match_mode: str = "contains",
) -> bool:
    if match_mode == "contains":
        return _normalize(pattern) in _normalize(text)
    if match_mode == "exact":
        return _normalize(pattern) == _normalize(text)
    if match_mode == "regex":
        return re.search(pattern, text, flags=re.IGNORECASE) is not None
    return False


def _term_score(
    *,
    page_text: str,
    terms: list[str],
) -> tuple[int, list[str]]:
    matched = [
        term
        for term in terms
        if _text_matches(text=page_text, pattern=term)
    ]
    return len(matched), matched


def classify_page_role(
    *,
    page_text: str,
    layout: dict[str, Any],
    page_number: int,
) -> dict[str, object]:
    """Classify a page role using explicit layout page_role_rules only."""
    rules = layout.get("page_role_rules", {})
    if not isinstance(rules, dict):
        return {
            "page_role": "unknown",
            "score": 0,
            "matched_terms": [],
            "cautions": ["page_role_rules missing"],
        }

    best_role = "unknown"
    best_score = 0
    best_terms: list[str] = []
    cautions: list[str] = []

    for role_name, rule in rules.items():
        if not isinstance(role_name, str) or not isinstance(rule, dict):
            continue

        all_of = _string_list(rule.get("all_of"))
        any_of = _string_list(rule.get("any_of"))
        none_of = _string_list(rule.get("none_of"))
        minimum_score = rule.get("minimum_score", 1)
        if not isinstance(minimum_score, int) or isinstance(minimum_score, bool):
            minimum_score = 1

        if any(_text_matches(text=page_text, pattern=term) for term in none_of):
            continue

        if not all(_text_matches(text=page_text, pattern=term) for term in all_of):
            continue

        score, matched_any = _term_score(page_text=page_text, terms=any_of)
        matched_terms = [
            *[
                term
                for term in all_of
                if _text_matches(text=page_text, pattern=term)
            ],
            *matched_any,
        ]

        if role_name == "first_page":
            non_generic_terms = [
                term
                for term in matched_terms
                if _normalize(term) not in GENERIC_FIRST_PAGE_TERMS
            ]
            if not non_generic_terms:
                cautions.append(
                    "generic term alone cannot classify first page"
                )
                continue

        total_score = len(all_of) + score
        if total_score >= minimum_score and total_score > best_score:
            best_role = role_name
            best_score = total_score
            best_terms = matched_terms

    return {
        "page_role": best_role,
        "score": best_score,
        "matched_terms": _unique(best_terms),
        "cautions": _unique(cautions),
    }


def _get_layouts(layout_knowledge: dict[str, Any]) -> list[dict[str, Any]]:
    layouts = layout_knowledge.get("issuer_layouts", [])
    if not isinstance(layouts, list):
        raise ValueError("issuer_layouts must be a list.")
    return [
        layout
        for layout in layouts
        if isinstance(layout, dict)
    ]


def _layout_schema_version(layout_knowledge: dict[str, Any]) -> str:
    version = layout_knowledge.get("schema_version", "")
    return str(version)


def _eligible_layouts(layouts: list[dict[str, Any]]) -> tuple[list[dict[str, Any]], list[str]]:
    cautions: list[str] = []
    eligible: list[dict[str, Any]] = []

    for layout in layouts:
        review_status = str(layout.get("review_status", "")).casefold()
        if review_status not in ACCEPTED_REVIEW_STATUSES:
            continue
        if review_status == "candidate":
            cautions.append("candidate layout requires review")
        eligible.append(layout)

    return eligible, _unique(cautions)


def _issuer_anchor_score(
    *,
    page_text: str,
    page_role: str,
    layout: dict[str, Any],
) -> tuple[float, list[str], list[str]]:
    anchors = layout.get("issuer_anchors", [])
    if not isinstance(anchors, list):
        return 0.0, [], ["issuer_anchors missing"]

    score = 0.0
    matched: list[str] = []
    cautions: list[str] = []

    for anchor in anchors:
        if not isinstance(anchor, dict):
            continue

        text = anchor.get("text")
        if not isinstance(text, str) or not text.strip():
            continue

        page_roles = _string_list(anchor.get("page_roles"))
        if page_roles and page_role not in page_roles:
            continue

        match_mode = str(anchor.get("match_mode", "contains"))
        required = anchor.get("required") is True
        weight = anchor.get("weight", 1)
        if not isinstance(weight, (int, float)) or isinstance(weight, bool):
            weight = 1

        if _text_matches(text=page_text, pattern=text, match_mode=match_mode):
            score += float(weight)
            matched.append(text)
        elif required:
            cautions.append(f"required issuer anchor missing: {text}")

    return score, _unique(matched), _unique(cautions)


def _match_document_type_signature(
    *,
    page_text: str,
    page_role: str,
    layout: dict[str, Any],
) -> tuple[dict[str, Any] | None, list[str], list[str]]:
    signatures = layout.get("document_type_signatures", [])
    if not isinstance(signatures, list):
        return None, [], ["document_type_signatures missing"]

    for signature in signatures:
        if not isinstance(signature, dict):
            continue

        page_roles = _string_list(signature.get("page_roles"))
        if page_roles and page_role not in page_roles:
            continue

        none_of = _string_list(signature.get("none_of"))
        if any(_text_matches(text=page_text, pattern=term) for term in none_of):
            continue

        all_of = _string_list(signature.get("all_of"))
        if not all(_text_matches(text=page_text, pattern=term) for term in all_of):
            continue

        minimum_score = signature.get("minimum_score", 1)
        if not isinstance(minimum_score, int) or isinstance(minimum_score, bool):
            minimum_score = 1

        score, matched_any = _term_score(
            page_text=page_text,
            terms=_string_list(signature.get("any_of")),
        )
        matched_terms = [
            *[
                term
                for term in all_of
                if _text_matches(text=page_text, pattern=term)
            ],
            *matched_any,
        ]
        if len(all_of) + score >= minimum_score:
            return signature, _unique(matched_terms), []

    return None, [], ["no document-type signature matched"]


def _canonicalize_document_type(
    *,
    document_type: str,
    canonical_hint: str,
    document_library: DocumentLibrary | None,
) -> str:
    if canonical_hint:
        return canonical_hint
    if not document_type or document_library is None:
        return document_type

    try:
        profile = document_library.get_document_type(document_type)
    except (DocumentLibraryError, FileNotFoundError, NotADirectoryError):
        return document_type

    canonical_name = profile.get("canonical_name") if profile else None
    return canonical_name if isinstance(canonical_name, str) else document_type


def _identifier_value_is_valid(
    *,
    document_library: DocumentLibrary | None,
    document_type: str,
    canonical_document_type: str,
    field: dict[str, object] | None,
) -> bool:
    if document_library is None or field is None:
        return True

    value = str(field.get("value", ""))
    role = str(field.get("field_role", ""))
    if not value or not role:
        return True

    for lookup_name in (canonical_document_type, document_type):
        if not lookup_name:
            continue
        try:
            validation = document_library.validate_identifier_value(
                lookup_name,
                field_role=role,
                value=value,
            )
        except (DocumentLibraryError, FileNotFoundError, NotADirectoryError):
            continue
        if validation is not None:
            return validation

    return True


def _select_layout(
    *,
    layouts: list[dict[str, Any]],
    pages: list[Any],
    expected_layout_id: str | None,
) -> tuple[dict[str, Any] | None, list[str]]:
    eligible, cautions = _eligible_layouts(layouts)

    if expected_layout_id:
        for layout in eligible:
            if layout.get("layout_id") == expected_layout_id:
                return layout, cautions
        return None, ["expected layout id was not found"]

    best_layout: dict[str, Any] | None = None
    best_score = 0.0

    for layout in eligible:
        score = 0.0
        for page in pages[:3]:
            role = classify_page_role(
                page_text=str(page.text),
                layout=layout,
                page_number=int(page.page_number),
            )
            if role["page_role"] == "unknown":
                continue
            issuer_score, _anchors, _anchor_cautions = _issuer_anchor_score(
                page_text=str(page.text),
                page_role=str(role["page_role"]),
                layout=layout,
            )
            score += issuer_score + float(role["score"])

        if score > best_score:
            best_layout = layout
            best_score = score

    if best_layout is None:
        return None, ["no eligible executable layout matched the PDF text"]

    return best_layout, cautions


def _field_by_role(
    fields: dict[str, dict[str, object]],
    role: str,
) -> dict[str, object] | None:
    for field in fields.values():
        if field.get("field_role") == role and field.get("status") == "found":
            return field
    return None


def _apply_precision(value: str, precision: str) -> str:
    if not value:
        return ""
    if precision == "year":
        return value[:4]
    if precision == "month":
        return value[:7]
    if precision == "day":
        return value[:10]
    return value


def _select_relevant_time(
    *,
    fields: dict[str, dict[str, object]],
    layout: dict[str, Any],
) -> tuple[str, str]:
    rule = layout.get("relevant_time_rule", {})
    if not isinstance(rule, dict):
        return "", ""

    roles = []
    preferred = rule.get("preferred_field_role")
    if isinstance(preferred, str) and preferred.strip():
        roles.append(preferred)
    roles.extend(_string_list(rule.get("fallback_field_roles")))
    precision = str(rule.get("output_precision", "day"))

    for role in roles:
        field = _field_by_role(fields, role)
        if field is None:
            continue
        value = str(field.get("value", ""))
        if value:
            return _apply_precision(value, precision), role

    return "", ""


def _start_evidence_for_page(
    *,
    page: Any,
    page_role: str,
    layout: dict[str, Any],
    document_library: DocumentLibrary | None,
) -> StartEvidence | None:
    if page_role != "first_page":
        return None

    issuer_score, issuer_matches, issuer_cautions = _issuer_anchor_score(
        page_text=str(page.text),
        page_role=page_role,
        layout=layout,
    )
    if issuer_score <= 0 or issuer_cautions:
        return None

    signature, signature_terms, signature_cautions = _match_document_type_signature(
        page_text=str(page.text),
        page_role=page_role,
        layout=layout,
    )
    if signature is None:
        return None

    extraction = execute_layout_extraction(
        pages=[
            SimpleNamespace(
                text=str(page.text),
                page_number=int(page.page_number),
                page_role=page_role,
            )
        ],
        layout=layout,
    )
    fields = extraction["fields"]
    assert isinstance(fields, dict)
    found_fields = [
        field
        for field in fields.values()
        if isinstance(field, dict) and field.get("status") == "found"
    ]
    if not found_fields:
        return None

    document_type = str(signature.get("document_type", ""))
    canonical_hint = str(signature.get("canonical_document_type_hint", ""))
    canonical_document_type = _canonicalize_document_type(
        document_type=document_type,
        canonical_hint=canonical_hint,
        document_library=document_library,
    )
    document_number_field = _field_by_role(fields, "document_number")
    if not _identifier_value_is_valid(
        document_library=document_library,
        document_type=document_type,
        canonical_document_type=canonical_document_type,
        field=document_number_field,
    ):
        return None

    field_confidences = [
        float(field.get("confidence", 0.0))
        for field in found_fields
    ]
    confidence = min(
        0.99,
        0.45
        + min(0.2, issuer_score * 0.04)
        + 0.2
        + min(0.25, sum(field_confidences) / max(len(field_confidences), 1) * 0.25),
    )

    return StartEvidence(
        page_number=int(page.page_number),
        confidence=confidence,
        issuer_score=issuer_score,
        document_type=document_type,
        canonical_document_type=canonical_document_type,
        field_values=fields,
        matched_terms=_unique([*issuer_matches, *signature_terms]),
        cautions=_unique(
            [
                *issuer_cautions,
                *signature_cautions,
                *[
                    caution
                    for caution in extraction.get("cautions", [])
                    if isinstance(caution, str)
                ],
            ]
        ),
    )


def _validate_full_coverage(
    *,
    start_pages: list[int],
    page_count: int,
) -> bool:
    if not start_pages or start_pages[0] != 1:
        return False
    if start_pages != sorted(set(start_pages)):
        return False
    if page_count < start_pages[-1]:
        return False
    return True


def _compatibility_result(
    *,
    source_pdf: Path,
    page_count: int,
) -> dict[str, object]:
    return {
        "source_pdf": str(source_pdf),
        "boundary_result": "uncertain",
        "confidence": 0.0,
        "selected_layout_id": None,
        "selected_issuer": "",
        "page_count": page_count,
        "documents": [],
        "cautions": ["layout schema 1.0 lacks executable extraction rules"],
    }


def detect_document_boundaries_from_layout(
    source_pdf: Path,
    *,
    layout_knowledge_path: Path,
    orsi_brain_path: Path,
    expected_layout_id: str | None = None,
) -> dict[str, object]:
    """Return conservative page ranges for one PDF using executable layout rules."""
    source_pdf = source_pdf.expanduser().resolve()
    layout_knowledge = _read_json_object(layout_knowledge_path)
    document_text = read_pdf_pages(source_pdf)
    schema_version = _layout_schema_version(layout_knowledge)

    if schema_version != "1.1":
        return _compatibility_result(
            source_pdf=source_pdf,
            page_count=document_text.page_count,
        )

    layout, cautions = _select_layout(
        layouts=_get_layouts(layout_knowledge),
        pages=document_text.pages,
        expected_layout_id=expected_layout_id,
    )
    if layout is None:
        return {
            "source_pdf": str(source_pdf),
            "boundary_result": "uncertain",
            "confidence": 0.0,
            "selected_layout_id": None,
            "selected_issuer": "",
            "page_count": document_text.page_count,
            "documents": [],
            "cautions": cautions,
        }

    try:
        document_library: DocumentLibrary | None = DocumentLibrary(orsi_brain_path)
    except Exception:
        document_library = None

    page_roles = [
        classify_page_role(
            page_text=str(page.text),
            layout=layout,
            page_number=int(page.page_number),
        )
        for page in document_text.pages
    ]
    start_evidence = [
        evidence
        for page, role in zip(document_text.pages, page_roles)
        for evidence in [
            _start_evidence_for_page(
                page=page,
                page_role=str(role["page_role"]),
                layout=layout,
                document_library=document_library,
            )
        ]
        if evidence is not None
        and evidence.confidence >= BOUNDARY_CONFIDENCE_THRESHOLD
    ]
    start_pages = [
        evidence.page_number
        for evidence in start_evidence
    ]

    if not _validate_full_coverage(
        start_pages=start_pages,
        page_count=document_text.page_count,
    ):
        return {
            "source_pdf": str(source_pdf),
            "boundary_result": "uncertain",
            "confidence": 0.0,
            "selected_layout_id": layout.get("layout_id"),
            "selected_issuer": layout.get("issuer", ""),
            "page_count": document_text.page_count,
            "documents": [],
            "cautions": _unique(
                [*cautions, "first-page evidence does not cover full PDF"]
            ),
        }

    documents: list[dict[str, object]] = []
    for index, evidence in enumerate(start_evidence):
        start_page = evidence.page_number
        end_page = (
            start_evidence[index + 1].page_number - 1
            if index + 1 < len(start_evidence)
            else document_text.page_count
        )
        issue_field = _field_by_role(
            evidence.field_values,
            "document_issue_date",
        )
        number_field = _field_by_role(
            evidence.field_values,
            "document_number",
        )
        relevant_time_value, relevant_time_role = _select_relevant_time(
            fields=evidence.field_values,
            layout=layout,
        )
        documents.append(
            {
                "document_number": index + 1,
                "start_page": start_page,
                "end_page": end_page,
                "page_count": end_page - start_page + 1,
                "issuer": str(layout.get("issuer", "")),
                "document_type": evidence.document_type,
                "canonical_document_type": evidence.canonical_document_type,
                "document_issue_date": (
                    str(issue_field.get("value", ""))
                    if issue_field is not None
                    else ""
                ),
                "relevant_time_value": relevant_time_value,
                "relevant_time_role": relevant_time_role,
                "document_identifier": (
                    str(number_field.get("value", ""))
                    if number_field is not None
                    else ""
                ),
                "layout_id": str(layout.get("layout_id", "")),
                "layout_version": str(layout.get("layout_version", "")),
                "confidence": evidence.confidence,
                "boundary_method": "issuer_layout_extraction_v1_1",
                "evidence": {
                    "matched_terms": evidence.matched_terms,
                    "fields": evidence.field_values,
                    "page_role": "first_page",
                    "issuer_score": evidence.issuer_score,
                },
            }
        )

    boundary_result = (
        "confirmed_multi_document"
        if len(documents) > 1
        else "single_document"
    )
    confidence = min(
        evidence.confidence
        for evidence in start_evidence
    )

    return {
        "source_pdf": str(source_pdf),
        "boundary_result": boundary_result,
        "confidence": confidence,
        "selected_layout_id": layout.get("layout_id"),
        "selected_issuer": layout.get("issuer", ""),
        "page_count": document_text.page_count,
        "documents": documents,
        "cautions": _unique(
            [
                *cautions,
                *[
                    caution
                    for role in page_roles
                    for caution in role.get("cautions", [])
                    if isinstance(caution, str)
                ],
                *[
                    caution
                    for evidence in start_evidence
                    for caution in evidence.cautions
                ],
            ]
        ),
    }
