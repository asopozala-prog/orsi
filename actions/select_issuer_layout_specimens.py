"""Select conservative issuer-layout specimen candidates."""

from __future__ import annotations

import csv
import json
import re
from pathlib import Path
from typing import Any


MAX_CANDIDATES_PER_ISSUER = 5
SUSPECTED_MULTI_DOCUMENT_PENALTY = 50
GENERIC_ORGANIZATION_WORDS = {
    "bank",
    "krankenkasse",
    "versicherung",
    "sparkasse",
    "gesellschaft",
    "gmbh",
    "ag",
    "mbh",
    "eg",
}
ISSUER_ASSOCIATION_SIGNALS = {
    "inventory issuer matches",
    "issuer appears in extracted keywords",
    "issuer name appears in filename",
    "issuer name appears in path",
}


class SpecimenSelectionError(RuntimeError):
    """Raised for safe specimen-selection failures."""


def normalize_text(value: str) -> str:
    """Normalize text for conservative matching."""
    return re.sub(
        r"\s+",
        " ",
        re.sub(r"[^0-9a-zA-ZäöüÄÖÜß]+", " ", value).lower(),
    ).strip()


def alias_is_useful(alias: str) -> bool:
    """Return whether an issuer alias is distinctive enough."""
    if not alias:
        return False

    words = alias.split()

    if len(words) == 1 and words[0] in GENERIC_ORGANIZATION_WORDS:
        return False

    if len(alias.replace(" ", "")) < 3:
        return False

    return True


def aliases_without_generic_words(alias: str) -> str:
    """Remove generic organization words when distinctive terms remain."""
    words = alias.split()
    distinctive_words = [
        word
        for word in words
        if word not in GENERIC_ORGANIZATION_WORDS
    ]

    if not distinctive_words or distinctive_words == words:
        return ""

    return " ".join(distinctive_words)


def build_issuer_aliases(issuer: str) -> list[str]:
    """Build deterministic conservative issuer aliases."""
    full_alias = normalize_text(
        re.sub(r"[()]+", " ", issuer)
    )
    raw_aliases = [full_alias]
    outside_parentheses = re.sub(r"\([^)]*\)", " ", issuer)
    outside_alias = normalize_text(outside_parentheses)

    if outside_alias:
        raw_aliases.append(outside_alias)

    for parenthetical in re.findall(r"\(([^)]*)\)", issuer):
        parenthetical_alias = normalize_text(parenthetical)

        if parenthetical_alias:
            raw_aliases.append(parenthetical_alias)

    for alias in list(raw_aliases):
        generic_removed = aliases_without_generic_words(alias)

        if generic_removed:
            raw_aliases.append(generic_removed)

    useful_aliases = [
        alias
        for alias in raw_aliases
        if alias_is_useful(alias)
    ]
    deduplicated = list(dict.fromkeys(useful_aliases))

    if full_alias in deduplicated:
        remaining = [
            alias
            for alias in deduplicated
            if alias != full_alias
        ]
        return [full_alias] + sorted(
            remaining,
            key=lambda alias: (
                -len(alias.split()),
                alias,
            ),
        )

    return sorted(
        deduplicated,
        key=lambda alias: (
            -len(alias.split()),
            alias,
        ),
    )


def parse_int(value: object) -> int | None:
    """Parse a positive integer from loose CSV/JSON metadata."""
    text = str(value or "").strip()

    if not text.isdecimal():
        return None

    parsed = int(text)
    return parsed if parsed > 0 else None


def read_json_object(path: Path) -> dict[str, Any]:
    """Read a UTF-8 JSON object."""
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError as error:
        raise SpecimenSelectionError(
            f"JSON input does not exist: {path}"
        ) from error
    except json.JSONDecodeError as error:
        raise SpecimenSelectionError(
            f"JSON input is not valid JSON: {path}"
        ) from error

    if not isinstance(value, dict):
        raise SpecimenSelectionError(
            f"JSON input must be an object: {path}"
        )

    return value


def read_inventory_rows(path: Path) -> list[dict[str, str]]:
    """Read inventory rows as dictionaries."""
    try:
        with path.open(newline="", encoding="utf-8") as input_file:
            return list(csv.DictReader(input_file))
    except FileNotFoundError as error:
        raise SpecimenSelectionError(
            f"Inventory input does not exist: {path}"
        ) from error


def extract_issuers(folder_analysis: dict[str, Any]) -> list[str]:
    """Extract issuer names from folder analysis JSON."""
    issuers = folder_analysis.get("issuers")

    if not isinstance(issuers, list):
        raise SpecimenSelectionError(
            "folder_analysis_result.json must contain an issuers list."
        )

    names: list[str] = []

    for issuer_entry in issuers:
        if not isinstance(issuer_entry, dict):
            continue

        issuer = issuer_entry.get("issuer")

        if isinstance(issuer, str) and issuer.strip():
            names.append(issuer.strip())

    return sorted(dict.fromkeys(names), key=normalize_text)


def extract_suspected_multi_document_filenames(
    folder_analysis: dict[str, Any],
) -> set[str]:
    """Extract filenames suspected to contain multiple documents."""
    suspected = folder_analysis.get("suspected_multi_document_files")

    if not isinstance(suspected, list):
        return set()

    filenames: set[str] = set()

    for item in suspected:
        if isinstance(item, dict) and isinstance(item.get("filename"), str):
            filenames.add(item["filename"])

    return filenames


def is_pdf_row(row: dict[str, str]) -> bool:
    """Return whether an inventory row describes a PDF."""
    filename = row.get("original_filename", "")
    current_path = row.get("current_path", "")
    file_type = row.get("file_type", "")

    return (
        file_type.upper() == "PDF"
        or filename.lower().endswith(".pdf")
        or current_path.lower().endswith(".pdf")
    )


def row_path(row: dict[str, str]) -> str:
    """Return the best available file path for an inventory row."""
    return row.get("current_path") or row.get("path") or ""


def row_filename(row: dict[str, str]) -> str:
    """Return the best available filename for an inventory row."""
    filename = row.get("original_filename") or Path(row_path(row)).name
    return filename


def contained_aliases(
    aliases: list[str],
    value: str,
) -> list[str]:
    """Return aliases contained in a normalized source value."""
    if not value:
        return []

    return [
        alias
        for alias in aliases
        if alias and alias in value
    ]


def score_candidate(
    *,
    issuer: str,
    row: dict[str, str],
    suspected_multi_document_filenames: set[str],
) -> tuple[int, list[str], list[str], dict[str, list[str]]]:
    """Score a candidate using conservative issuer and file signals."""
    score = 0
    signals: list[str] = []
    cautions: list[str] = []
    issuer_aliases = build_issuer_aliases(issuer)
    matched_aliases: dict[str, list[str]] = {
        "inventory_issuer": [],
        "keywords": [],
        "filename": [],
        "path": [],
    }
    filename = row_filename(row)
    filename_normalized = normalize_text(filename)
    path_normalized = normalize_text(row_path(row))
    inventory_issuer = normalize_text(row.get("issuer", ""))
    keywords = normalize_text(row.get("keywords", ""))
    page_count = parse_int(row.get("page_count"))
    size_bytes = parse_int(row.get("size_bytes"))
    text_source = normalize_text(row.get("text_source", ""))

    inventory_matches = [
        alias
        for alias in issuer_aliases
        if inventory_issuer and inventory_issuer == alias
    ]

    if inventory_matches:
        score += 100
        signals.append("inventory issuer matches")
        matched_aliases["inventory_issuer"] = inventory_matches

    keyword_matches = contained_aliases(issuer_aliases, keywords)

    if keyword_matches:
        score += 45
        signals.append("issuer appears in extracted keywords")
        matched_aliases["keywords"] = keyword_matches

    filename_matches = contained_aliases(issuer_aliases, filename_normalized)

    if filename_matches:
        score += 20
        signals.append("issuer name appears in filename")
        matched_aliases["filename"] = filename_matches

        if not inventory_matches and not keyword_matches:
            cautions.append("filename-only issuer signal requires review")

    path_matches = contained_aliases(issuer_aliases, path_normalized)

    if path_matches:
        score += 10
        signals.append("issuer name appears in path")
        matched_aliases["path"] = path_matches

    if page_count is not None:
        if page_count <= 3:
            score += 20
            signals.append("small page count")
        elif page_count <= 6:
            score += 10
            signals.append("moderate page count")
        else:
            score -= 10
            cautions.append("higher page count")
    else:
        cautions.append("missing or unreadable page count")

    if size_bytes is not None:
        if size_bytes <= 1_000_000:
            score += 15
            signals.append("small file size")
        elif size_bytes <= 5_000_000:
            score += 5
            signals.append("moderate file size")
        else:
            score -= 10
            cautions.append("large file size")

    if text_source and text_source != "unreadable":
        score += 10
        signals.append("readable text source")
    elif text_source == "unreadable":
        score -= 20
        cautions.append("unreadable text source")

    if filename in suspected_multi_document_filenames:
        score -= SUSPECTED_MULTI_DOCUMENT_PENALTY
        cautions.append("suspected multi-document file")
    else:
        signals.append("not suspected multi-document")

    if "attachment" in filename_normalized or "anlage" in filename_normalized:
        score -= 15
        cautions.append("filename suggests attachment")

    if "formular" in filename_normalized or "blank" in filename_normalized:
        score -= 15
        cautions.append("filename suggests form or blank")

    return score, signals, cautions, matched_aliases


def build_candidates_for_issuer(
    *,
    issuer: str,
    inventory_rows: list[dict[str, str]],
    suspected_multi_document_filenames: set[str],
) -> list[dict[str, Any]]:
    """Build ranked specimen candidates for one issuer."""
    scored_candidates: list[tuple[int, str, dict[str, Any]]] = []

    for row in inventory_rows:
        if not is_pdf_row(row):
            continue

        score, signals, cautions, matched_aliases = score_candidate(
            issuer=issuer,
            row=row,
            suspected_multi_document_filenames=(
                suspected_multi_document_filenames
            ),
        )

        if not any(
            signal in ISSUER_ASSOCIATION_SIGNALS
            for signal in signals
        ):
            continue

        path = row_path(row)
        filename = row_filename(row)
        page_count = parse_int(row.get("page_count"))
        size_bytes = parse_int(row.get("size_bytes")) or 0

        candidate = {
            "filename": filename,
            "path": path,
            "page_count": page_count,
            "size_bytes": size_bytes,
            "rank": 0,
            "selection_signals": signals,
            "cautions": cautions,
            "matched_aliases": matched_aliases,
        }
        scored_candidates.append((score, filename, candidate))

    scored_candidates.sort(
        key=lambda item: (
            -item[0],
            item[1].lower(),
        )
    )

    candidates = [
        candidate
        for _, _, candidate in scored_candidates[:MAX_CANDIDATES_PER_ISSUER]
    ]

    for index, candidate in enumerate(candidates, start=1):
        candidate["rank"] = index

    return candidates


def select_issuer_layout_specimens(
    target_folder: Path,
    folder_analysis_result_json: Path,
    inventory_csv: Path,
    output_path: Path,
) -> dict[str, Any]:
    """Create conservative issuer specimen candidate JSON."""
    target = target_folder.expanduser().resolve()

    if not target.exists() or not target.is_dir():
        raise SpecimenSelectionError(
            f"Target folder does not exist or is not a folder: {target}"
        )

    folder_analysis_path = folder_analysis_result_json.expanduser().resolve()
    inventory_path = inventory_csv.expanduser().resolve()
    output = output_path.expanduser().resolve()
    folder_analysis = read_json_object(folder_analysis_path)
    inventory_rows = read_inventory_rows(inventory_path)
    issuers = extract_issuers(folder_analysis)
    suspected_multi_document_filenames = (
        extract_suspected_multi_document_filenames(folder_analysis)
    )

    result = {
        "target_folder": str(target),
        "source_folder_analysis_result": str(folder_analysis_path),
        "source_inventory": str(inventory_path),
        "issuers": [
            {
                "issuer": issuer,
                "candidate_files": build_candidates_for_issuer(
                    issuer=issuer,
                    inventory_rows=inventory_rows,
                    suspected_multi_document_filenames=(
                        suspected_multi_document_filenames
                    ),
                ),
                "selected_file": None,
            }
            for issuer in issuers
        ],
    }

    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(
        json.dumps(result, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    return result
