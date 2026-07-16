"""Execute machine-readable issuer-layout extraction rules on page text."""

from __future__ import annotations

from dataclasses import asdict, dataclass
from datetime import datetime
import re
from typing import Any


SUPPORTED_MATCH_MODES = {"contains", "exact", "regex"}
SUPPORTED_RANKING = {
    "anchor_same_line",
    "anchor_nearest",
    "first_page",
    "earliest_text_position",
}
SUPPORTED_NORMALIZATION_TYPES = {"date", "identifier", "text"}
GERMAN_MONTHS = {
    "januar": "01",
    "februar": "02",
    "maerz": "03",
    "märz": "03",
    "april": "04",
    "mai": "05",
    "juni": "06",
    "juli": "07",
    "august": "08",
    "september": "09",
    "oktober": "10",
    "november": "11",
    "dezember": "12",
}


class LayoutExtractionError(RuntimeError):
    """Raised when an executable extraction rule is malformed."""


@dataclass(frozen=True)
class ExtractionCandidate:
    """One candidate value found by an executable layout field rule."""

    field_name: str
    field_role: str
    raw_value: str
    normalized_value: str
    page_number: int
    line_number: int
    anchor_label: str
    confidence: float
    reasons: list[str]
    cautions: list[str]


def _require_string(value: Any, field_name: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise LayoutExtractionError(f"Required string missing: {field_name}")
    return value.strip()


def _require_list(value: Any, field_name: str) -> list[Any]:
    if not isinstance(value, list):
        raise LayoutExtractionError(f"Required list missing: {field_name}")
    return value


def _string_list(value: Any, field_name: str) -> list[str]:
    items = _require_list(value, field_name)
    if not all(isinstance(item, str) for item in items):
        raise LayoutExtractionError(f"Expected string list: {field_name}")
    return [item for item in items if item.strip()]


def _normalize_text(value: str) -> str:
    return " ".join(value.casefold().split())


def _line_matches(
    *,
    line: str,
    pattern: str,
    match_mode: str,
) -> bool:
    if match_mode == "contains":
        return _normalize_text(pattern) in _normalize_text(line)
    if match_mode == "exact":
        return _normalize_text(pattern) == _normalize_text(line)
    if match_mode == "regex":
        return re.search(pattern, line, flags=re.IGNORECASE) is not None
    raise LayoutExtractionError(f"Unsupported match mode: {match_mode}")


def _validate_rule(rule: dict[str, Any]) -> None:
    required_keys = {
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
    missing = sorted(required_keys - set(rule.keys()))
    if missing:
        raise LayoutExtractionError(
            f"Field rule is missing required keys: {', '.join(missing)}"
        )

    _require_string(rule.get("field_name"), "field_name")
    _require_string(rule.get("field_role"), "field_role")
    value_type = _require_string(rule.get("value_type"), "value_type")
    if value_type not in {"date", "identifier", "text"}:
        raise LayoutExtractionError(f"Unsupported value_type: {value_type}")

    match_mode = _require_string(rule.get("anchor_match_mode"), "anchor_match_mode")
    if match_mode not in SUPPORTED_MATCH_MODES:
        raise LayoutExtractionError(f"Unsupported match mode: {match_mode}")

    for field_name in (
        "page_roles",
        "anchor_labels",
        "value_regex_patterns",
        "nearby_required",
        "nearby_optional",
        "exclude_labels",
        "exclude_context",
        "candidate_ranking",
    ):
        _string_list(rule.get(field_name), field_name)

    for ranking in _string_list(rule.get("candidate_ranking"), "candidate_ranking"):
        if ranking not in SUPPORTED_RANKING:
            raise LayoutExtractionError(f"Unsupported ranking: {ranking}")

    search_scope = rule.get("search_scope")
    if not isinstance(search_scope, dict):
        raise LayoutExtractionError("search_scope must be an object.")
    if not isinstance(search_scope.get("same_line"), bool):
        raise LayoutExtractionError("search_scope.same_line must be boolean.")
    for key in ("following_lines", "preceding_lines"):
        value = search_scope.get(key)
        if not isinstance(value, int) or isinstance(value, bool) or value < 0:
            raise LayoutExtractionError(f"search_scope.{key} must be >= 0.")

    normalization = rule.get("normalization")
    if not isinstance(normalization, dict):
        raise LayoutExtractionError("normalization must be an object.")
    normalization_type = _require_string(normalization.get("type"), "normalization.type")
    if normalization_type not in SUPPORTED_NORMALIZATION_TYPES:
        raise LayoutExtractionError(
            f"Unsupported normalization type: {normalization_type}"
        )

    if not isinstance(rule.get("required"), bool):
        raise LayoutExtractionError("required must be boolean.")
    weight = rule.get("confidence_weight")
    if not isinstance(weight, (int, float)) or isinstance(weight, bool) or weight <= 0:
        raise LayoutExtractionError("confidence_weight must be positive.")

    for pattern in _string_list(rule.get("value_regex_patterns"), "value_regex_patterns"):
        try:
            compiled = re.compile(pattern)
        except re.error as error:
            raise LayoutExtractionError(f"Invalid value regex: {pattern}") from error
        if "value" not in compiled.groupindex:
            raise LayoutExtractionError(
                f"Value regex must contain named group 'value': {pattern}"
            )


def _normalize_date(raw_value: str, normalization: dict[str, Any]) -> str:
    value = " ".join(raw_value.strip().split())

    if re.fullmatch(r"\d{4}", value):
        return value

    if re.fullmatch(r"\d{2}[.]\d{4}", value):
        month, year = value.split(".")
        return f"{year}-{month}"

    if re.fullmatch(r"\d{1,2}[.]\d{1,2}[.]\d{4}", value):
        return datetime.strptime(value, "%d.%m.%Y").strftime("%Y-%m-%d")

    month_match = re.fullmatch(r"([A-Za-zÄÖÜäöüß]+)\s+(\d{4})", value)
    if month_match:
        month_name = month_match.group(1).casefold()
        month = GERMAN_MONTHS.get(month_name)
        if month:
            return f"{month_match.group(2)}-{month}"

    accepted_formats = normalization.get("accepted_input_formats", [])
    if accepted_formats:
        raise LayoutExtractionError(
            f"Date value did not match accepted formats: {value}"
        )
    return value


def _normalize_identifier(raw_value: str, normalization: dict[str, Any]) -> str:
    value = raw_value.strip()
    if normalization.get("strip_whitespace") is True:
        value = re.sub(r"\s+", "", value)
    else:
        value = " ".join(value.split())
    if normalization.get("uppercase") is True:
        value = value.upper()
    return value


def _normalize_value(
    *,
    raw_value: str,
    normalization: dict[str, Any],
) -> str:
    normalization_type = str(normalization.get("type", ""))
    if normalization_type == "date":
        return _normalize_date(raw_value, normalization)
    if normalization_type == "identifier":
        return _normalize_identifier(raw_value, normalization)
    if normalization_type == "text":
        return " ".join(raw_value.strip().split())
    raise LayoutExtractionError(f"Unsupported normalization type: {normalization_type}")


def _window_lines(
    *,
    lines: list[tuple[int, str]],
    anchor_index: int,
    search_scope: dict[str, Any],
) -> list[tuple[int, str]]:
    start = max(0, anchor_index - int(search_scope.get("preceding_lines", 0)))
    end = min(len(lines), anchor_index + int(search_scope.get("following_lines", 0)) + 1)
    if not search_scope.get("same_line", False):
        return [
            item
            for index, item in enumerate(lines[start:end], start=start)
            if index != anchor_index
        ]
    return lines[start:end]


def _contains_exclusion(
    *,
    text: str,
    exclusions: list[str],
) -> bool:
    normalized = _normalize_text(text)
    return any(_normalize_text(exclusion) in normalized for exclusion in exclusions)


def _ranking_key(
    *,
    candidate: ExtractionCandidate,
    page_number: int,
    anchor_line_number: int,
    ranking: list[str],
) -> tuple[Any, ...]:
    values: list[Any] = []
    for item in ranking:
        if item == "anchor_same_line":
            values.append(0 if candidate.line_number == anchor_line_number else 1)
        elif item == "anchor_nearest":
            values.append(abs(candidate.line_number - anchor_line_number))
        elif item == "first_page":
            values.append(0 if page_number == 1 else 1)
        elif item == "earliest_text_position":
            values.append(candidate.line_number)
    values.append(candidate.raw_value)
    return tuple(values)


def execute_field_rule(
    *,
    page_text: str,
    page_number: int,
    page_role: str,
    rule: dict[str, Any],
) -> list[ExtractionCandidate]:
    """Execute one field rule against one page and return all candidates."""
    _validate_rule(rule)

    if page_role not in _string_list(rule.get("page_roles"), "page_roles"):
        return []

    raw_lines = [
        line.strip()
        for line in page_text.splitlines()
        if line.strip()
    ]
    lines = [
        (index + 1, line)
        for index, line in enumerate(raw_lines)
    ]
    match_mode = str(rule["anchor_match_mode"])
    anchors = _string_list(rule["anchor_labels"], "anchor_labels")
    exclusions = [
        *_string_list(rule["exclude_labels"], "exclude_labels"),
        *_string_list(rule["exclude_context"], "exclude_context"),
    ]
    patterns = [
        re.compile(pattern, flags=re.IGNORECASE)
        for pattern in _string_list(rule["value_regex_patterns"], "value_regex_patterns")
    ]
    candidates: list[tuple[ExtractionCandidate, int]] = []

    for anchor_index, (anchor_line_number, line) in enumerate(lines):
        for anchor_label in anchors:
            if not _line_matches(
                line=line,
                pattern=anchor_label,
                match_mode=match_mode,
            ):
                continue

            window = _window_lines(
                lines=lines,
                anchor_index=anchor_index,
                search_scope=rule["search_scope"],
            )
            window_text = "\n".join(window_line for _number, window_line in window)

            if _contains_exclusion(text=window_text, exclusions=exclusions):
                continue

            for line_number, candidate_line in window:
                for pattern in patterns:
                    match = pattern.search(candidate_line)
                    if not match:
                        continue

                    raw_value = match.group("value").strip()
                    try:
                        normalized_value = _normalize_value(
                            raw_value=raw_value,
                            normalization=rule["normalization"],
                        )
                    except LayoutExtractionError as error:
                        candidates.append(
                            (
                                ExtractionCandidate(
                                    field_name=str(rule["field_name"]),
                                    field_role=str(rule["field_role"]),
                                    raw_value=raw_value,
                                    normalized_value="",
                                    page_number=page_number,
                                    line_number=line_number,
                                    anchor_label=anchor_label,
                                    confidence=0.0,
                                    reasons=[],
                                    cautions=[str(error)],
                                ),
                                anchor_line_number,
                            )
                        )
                        continue

                    reasons = [
                        "anchor matched",
                        "value regex matched",
                    ]
                    if line_number == anchor_line_number:
                        reasons.append("anchor_same_line")

                    confidence = min(
                        0.99,
                        0.65 + (float(rule["confidence_weight"]) * 0.08),
                    )
                    candidates.append(
                        (
                            ExtractionCandidate(
                                field_name=str(rule["field_name"]),
                                field_role=str(rule["field_role"]),
                                raw_value=raw_value,
                                normalized_value=normalized_value,
                                page_number=page_number,
                                line_number=line_number,
                                anchor_label=anchor_label,
                                confidence=confidence,
                                reasons=reasons,
                                cautions=[],
                            ),
                            anchor_line_number,
                        )
                    )

    ranking = _string_list(rule["candidate_ranking"], "candidate_ranking")
    ranked = sorted(
        candidates,
        key=lambda item: _ranking_key(
            candidate=item[0],
            page_number=page_number,
            anchor_line_number=item[1],
            ranking=ranking,
        ),
    )
    return [candidate for candidate, _anchor_line_number in ranked]


def execute_layout_extraction(
    *,
    pages: list[object],
    layout: dict[str, Any],
) -> dict[str, object]:
    """Execute all field rules and select one best candidate per field."""
    rules = layout.get("field_extraction_rules", [])
    if not isinstance(rules, list):
        raise LayoutExtractionError("field_extraction_rules must be a list.")

    all_candidates: list[ExtractionCandidate] = []
    cautions: list[str] = []
    fields: dict[str, dict[str, object]] = {}

    for rule in rules:
        if not isinstance(rule, dict):
            raise LayoutExtractionError("field_extraction_rules entries must be objects.")

        field_name = _require_string(rule.get("field_name"), "field_name")
        field_role = _require_string(rule.get("field_role"), "field_role")
        field_candidates: list[ExtractionCandidate] = []

        for page in pages:
            page_text = str(getattr(page, "text", ""))
            page_number = int(getattr(page, "page_number", 0))
            page_role = str(getattr(page, "page_role", ""))
            field_candidates.extend(
                execute_field_rule(
                    page_text=page_text,
                    page_number=page_number,
                    page_role=page_role,
                    rule=rule,
                )
            )

        valid_candidates = [
            candidate
            for candidate in field_candidates
            if candidate.normalized_value and not candidate.cautions
        ]
        all_candidates.extend(field_candidates)

        if not valid_candidates:
            fields[field_name] = {
                "status": "not_found",
                "field_role": field_role,
                "value": "",
                "raw_value": "",
                "page_number": None,
                "confidence": 0.0,
                "reasons": [],
            }
            continue

        best_candidate = valid_candidates[0]
        ambiguous = (
            len(valid_candidates) > 1
            and valid_candidates[1].normalized_value
            != best_candidate.normalized_value
        )
        fields[field_name] = {
            "status": "ambiguous" if ambiguous else "found",
            "field_role": best_candidate.field_role,
            "value": best_candidate.normalized_value,
            "raw_value": best_candidate.raw_value,
            "page_number": best_candidate.page_number,
            "confidence": best_candidate.confidence,
            "reasons": best_candidate.reasons,
        }
        if ambiguous:
            cautions.append(f"ambiguous candidates for {field_name}")

    return {
        "fields": fields,
        "candidates": [asdict(candidate) for candidate in all_candidates],
        "cautions": cautions,
    }
