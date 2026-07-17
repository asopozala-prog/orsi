"""Enrich the existing Stage-1 inventory from folder knowledge."""

from __future__ import annotations

import argparse
import csv
from collections import Counter
from dataclasses import dataclass
from datetime import UTC, datetime
import json
from pathlib import Path
import re
from tempfile import NamedTemporaryFile
from typing import Any
import unicodedata

from actions.document_library import (
    DocumentLibrary,
    DocumentLibraryError,
    normalize_document_name,
)
from actions.format_folder_analysis_report import build_folder_analysis_report


PROJECT_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_ORSI_BRAIN_PATH = PROJECT_ROOT / "orsi_brain"

ENRICHABLE_COLUMNS = {
    "issuer",
    "document_type",
    "canonical_document_type",
    "extraction_status",
    "last_inspected_at",
}

SOURCE_PRIORITY = {
    "filename": 1,
    "keywords": 2,
    "primary_recognition_term": 3,
    "related_terms": 4,
}

ISSUER_SOURCE_PRIORITY = {
    "filename": 1,
    "folder_path": 2,
    "keywords": 3,
}

GENERIC_ORGANIZATION_WORDS = {
    "ag",
    "aktiengesellschaft",
    "bank",
    "deutsche",
    "gesellschaft",
    "gesundheit",
    "gmbh",
    "krankenkasse",
    "kreditbank",
    "mbh",
    "sparkasse",
    "versicherung",
}

PARENTHETICAL_PATTERN = re.compile(r"\(([^()]*)\)")


class Stage1InventoryEnrichmentError(RuntimeError):
    """Raised when Stage-1 inventory enrichment cannot proceed safely."""


@dataclass(frozen=True)
class DocumentCandidate:
    """One issuer-taxonomy document-type candidate."""

    issuer: str
    document_type: str
    primary_recognition_term: str
    related_terms: tuple[str, ...]


@dataclass(frozen=True)
class CandidateMatch:
    """One conservative row-to-taxonomy match."""

    candidate: DocumentCandidate
    priority: int
    source: str


@dataclass(frozen=True)
class IssuerMatch:
    """One conservative row-to-issuer match."""

    issuer: str
    priority: int
    source: str


@dataclass(frozen=True)
class RowEnrichment:
    """Confident enrichment values for one inventory row."""

    issuer: str
    document_type: str = ""
    canonical_document_type: str = ""


def utc_now_iso() -> str:
    """Return a UTC ISO-8601 timestamp."""
    return datetime.now(UTC).isoformat().replace("+00:00", "Z")


def default_inventory_path(target_folder: Path) -> Path:
    """Return the default Stage-1 inventory path."""
    return target_folder.expanduser().resolve() / "_orsi" / "inventory.csv"


def default_folder_analysis_path(target_folder: Path) -> Path:
    """Return the default folder-analysis JSON path."""
    return (
        target_folder.expanduser().resolve()
        / "_orsi"
        / "folder_knowledge"
        / "folder_analysis_result.json"
    )


def default_issuer_taxonomy_path(target_folder: Path) -> Path:
    """Return the default issuer-document-taxonomy JSON path."""
    return (
        target_folder.expanduser().resolve()
        / "_orsi"
        / "folder_knowledge"
        / "issuer_document_taxonomy.json"
    )


def default_report_path(target_folder: Path) -> Path:
    """Return the default human folder-report path."""
    return target_folder.expanduser().resolve() / "_orsi" / "folder_report.txt"


def normalize_text(value: str) -> str:
    """Normalize text into lowercase alphanumeric word tokens."""
    normalized = unicodedata.normalize("NFKC", value).casefold()

    return " ".join(
        part
        for part in re.split(
            r"[^0-9A-Za-zÀ-ÖØ-öø-ÿ]+",
            normalized,
        )
        if part
    )


def normalize_compact(value: str) -> str:
    """Normalize text and remove all separators."""
    normalized = unicodedata.normalize("NFKC", value).casefold()

    return "".join(
        character
        for character in normalized
        if character.isalnum()
    )


def contains_term(source: str, term: str) -> bool:
    """Return whether source contains term as complete normalized words."""
    normalized_source = f" {normalize_text(source)} "
    normalized_term = normalize_text(term)

    if not normalized_term:
        return False

    return f" {normalized_term} " in normalized_source


def is_generic_alias(alias: str) -> bool:
    """Return whether an alias contains only generic organization words."""
    words = normalize_text(alias).split()

    return bool(words) and all(
        word in GENERIC_ORGANIZATION_WORDS
        for word in words
    )


def add_alias(
    aliases: set[str],
    value: str,
) -> None:
    """Add one normalized, distinctive issuer alias."""
    alias = normalize_text(value)

    if len(normalize_compact(alias)) < 3:
        return

    if is_generic_alias(alias):
        return

    aliases.add(alias)


def remove_generic_words(value: str) -> str:
    """Remove generic organization words when distinctive words remain."""
    words = normalize_text(value).split()

    distinctive_words = [
        word
        for word in words
        if word not in GENERIC_ORGANIZATION_WORDS
    ]

    if not distinctive_words:
        return ""

    return " ".join(distinctive_words)


def meaningful_alias_tokens(value: str) -> list[str]:
    """Return distinctive individual words or acronyms from an issuer name."""
    tokens: list[str] = []

    for token in normalize_text(value).split():
        if len(token) < 3:
            continue

        if token in GENERIC_ORGANIZATION_WORDS:
            continue

        tokens.append(token)

    return tokens


def build_issuer_aliases(issuer: str) -> list[str]:
    """Build deterministic generic aliases for one issuer name."""
    normalized_issuer = normalize_text(issuer)

    if not normalized_issuer:
        return []

    aliases: set[str] = set()
    base_candidates: list[str] = [normalized_issuer]

    parenthetical_values = [
        match.group(1)
        for match in PARENTHETICAL_PATTERN.finditer(issuer)
    ]
    base_candidates.extend(parenthetical_values)

    outside_parentheses = PARENTHETICAL_PATTERN.sub(" ", issuer)
    base_candidates.append(outside_parentheses)

    for candidate in list(base_candidates):
        stripped_generic = remove_generic_words(candidate)

        if stripped_generic:
            base_candidates.append(stripped_generic)

        base_candidates.extend(
            meaningful_alias_tokens(candidate)
        )

    for candidate in base_candidates:
        add_alias(aliases, candidate)

        compact = normalize_compact(candidate)

        if len(compact) >= 3:
            add_alias(aliases, compact)

    full_alias = normalized_issuer

    remaining_aliases = sorted(
        aliases.difference({full_alias}),
        key=lambda alias: (
            -len(normalize_compact(alias)),
            -len(alias.split()),
            alias,
        ),
    )

    if full_alias in aliases:
        return [full_alias, *remaining_aliases]

    return remaining_aliases


def issuer_alias_matches(
    source: str,
    alias: str,
) -> bool:
    """Match an issuer alias against one inventory evidence source."""
    normalized_alias = normalize_text(alias)

    if not normalized_alias:
        return False

    if contains_term(source, normalized_alias):
        return True

    compact_alias = normalize_compact(normalized_alias)

    if len(compact_alias) < 3:
        return False

    source_tokens = normalize_text(source).split()

    for token in source_tokens:
        compact_token = normalize_compact(token)

        if not compact_token:
            continue

        if compact_token == compact_alias:
            return True

        if compact_token.startswith(compact_alias):
            return True

    return False


def read_json_object(path: Path) -> dict[str, Any]:
    """Read a required UTF-8 JSON object."""
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError as error:
        raise Stage1InventoryEnrichmentError(
            f"JSON file does not exist: {path}"
        ) from error
    except json.JSONDecodeError as error:
        raise Stage1InventoryEnrichmentError(
            f"JSON file is invalid: {path}"
        ) from error

    if not isinstance(value, dict):
        raise Stage1InventoryEnrichmentError(
            f"JSON file must contain an object: {path}"
        )

    return value


def read_optional_json_object(path: Path) -> dict[str, Any] | None:
    """Read an optional UTF-8 JSON object."""
    if not path.exists():
        return None

    return read_json_object(path)


def read_inventory(
    path: Path,
) -> tuple[list[dict[str, str]], list[str]]:
    """Read the existing inventory while preserving header order."""
    try:
        with path.open(
            "r",
            encoding="utf-8",
            newline="",
        ) as input_file:
            reader = csv.DictReader(input_file)
            fieldnames = list(reader.fieldnames or [])

            rows = [
                {
                    fieldname: row.get(fieldname, "") or ""
                    for fieldname in fieldnames
                }
                for row in reader
            ]
    except FileNotFoundError as error:
        raise Stage1InventoryEnrichmentError(
            f"Inventory CSV does not exist: {path}"
        ) from error

    if not fieldnames:
        raise Stage1InventoryEnrichmentError(
            f"Inventory CSV has no header: {path}"
        )

    return rows, fieldnames


def write_inventory_atomic(
    *,
    path: Path,
    rows: list[dict[str, str]],
    fieldnames: list[str],
) -> bool:
    """Write inventory atomically only when content changes."""
    with NamedTemporaryFile(
        "w",
        encoding="utf-8",
        newline="",
        dir=path.parent,
        delete=False,
    ) as output:
        temporary_path = Path(output.name)

        writer = csv.DictWriter(
            output,
            fieldnames=fieldnames,
        )
        writer.writeheader()
        writer.writerows(rows)

    new_text = temporary_path.read_text(encoding="utf-8")
    old_text = (
        path.read_text(encoding="utf-8")
        if path.exists()
        else ""
    )

    if new_text == old_text:
        temporary_path.unlink()
        return False

    temporary_path.replace(path)
    return True


def load_document_library(
    orsi_brain_path: Path,
) -> DocumentLibrary | None:
    """Load the German Document Library when available."""
    library = DocumentLibrary(orsi_brain_path)

    try:
        library.metadata
    except (
        DocumentLibraryError,
        FileNotFoundError,
        NotADirectoryError,
    ):
        return None

    return library


def require_string(
    value: Any,
    field_name: str,
) -> str:
    """Return one non-empty string field."""
    if not isinstance(value, str) or not value.strip():
        raise Stage1InventoryEnrichmentError(
            "JSON field must be a non-empty string: "
            f"{field_name}"
        )

    return value.strip()


def optional_string_list(
    value: Any,
    field_name: str,
) -> list[str]:
    """Return a string list or fail safely."""
    if (
        not isinstance(value, list)
        or not all(isinstance(item, str) for item in value)
    ):
        raise Stage1InventoryEnrichmentError(
            "JSON field must be a string list: "
            f"{field_name}"
        )

    return [
        item.strip()
        for item in value
        if item.strip()
    ]


def canonical_document_type_for(
    *,
    document_library: DocumentLibrary | None,
    document_type: str,
) -> str:
    """Return the canonical Document Library type when known."""
    if document_library is None:
        return ""

    try:
        profile = document_library.get_document_type(
            document_type
        )
    except (
        DocumentLibraryError,
        FileNotFoundError,
        NotADirectoryError,
    ):
        return ""

    if profile is None:
        return ""

    canonical_name = profile.get("canonical_name")

    if not isinstance(canonical_name, str):
        return ""

    return canonical_name.strip()


def parse_candidate_source(
    source: dict[str, Any],
    *,
    require_related_terms: bool,
) -> list[DocumentCandidate]:
    """Build document candidates from one issuer-knowledge JSON object."""
    issuers = source.get("issuers")

    if not isinstance(issuers, list):
        raise Stage1InventoryEnrichmentError(
            "Issuer knowledge must contain an issuers list."
        )

    candidates: list[DocumentCandidate] = []

    for issuer_entry in issuers:
        if not isinstance(issuer_entry, dict):
            raise Stage1InventoryEnrichmentError(
                "Each issuers entry must be an object."
            )

        issuer = require_string(
            issuer_entry.get("issuer"),
            "issuers[].issuer",
        )
        document_types = issuer_entry.get(
            "possible_document_types"
        )

        if not isinstance(document_types, list):
            raise Stage1InventoryEnrichmentError(
                "issuers[].possible_document_types must be a list."
            )

        for document_type_entry in document_types:
            if not isinstance(document_type_entry, dict):
                raise Stage1InventoryEnrichmentError(
                    "Each possible_document_types entry "
                    "must be an object."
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

            raw_related_terms = document_type_entry.get(
                "related_terms"
            )

            if raw_related_terms is None and not require_related_terms:
                related_terms: list[str] = []
            else:
                related_terms = optional_string_list(
                    raw_related_terms,
                    "possible_document_types[].related_terms",
                )

            candidates.append(
                DocumentCandidate(
                    issuer=issuer,
                    document_type=document_type,
                    primary_recognition_term=(
                        primary_recognition_term
                    ),
                    related_terms=tuple(related_terms),
                )
            )

    return candidates


def candidate_key(
    candidate: DocumentCandidate,
) -> tuple[str, str]:
    """Return the normalized identity of one issuer document type."""
    return (
        normalize_document_name(candidate.issuer),
        normalize_document_name(candidate.document_type),
    )


def merge_candidates(
    *,
    taxonomy_candidates: list[DocumentCandidate],
    observed_candidates: list[DocumentCandidate],
) -> list[DocumentCandidate]:
    """
    Merge comprehensive taxonomy with observed folder knowledge.

    Taxonomy provides the broad document vocabulary.
    Folder knowledge contributes observed-only types and supporting terms.
    """
    observed_by_key = {
        candidate_key(candidate): candidate
        for candidate in observed_candidates
    }

    merged: list[DocumentCandidate] = []
    seen: set[tuple[str, str]] = set()

    for taxonomy_candidate in taxonomy_candidates:
        key = candidate_key(taxonomy_candidate)
        observed_candidate = observed_by_key.get(key)

        related_terms = list(
            taxonomy_candidate.related_terms
        )

        if observed_candidate is not None:
            for term in observed_candidate.related_terms:
                normalized_term = normalize_text(term)

                if not normalized_term:
                    continue

                if any(
                    normalize_text(existing) == normalized_term
                    for existing in related_terms
                ):
                    continue

                related_terms.append(term)

        merged.append(
            DocumentCandidate(
                issuer=taxonomy_candidate.issuer,
                document_type=taxonomy_candidate.document_type,
                primary_recognition_term=(
                    taxonomy_candidate.primary_recognition_term
                ),
                related_terms=tuple(related_terms),
            )
        )
        seen.add(key)

    for observed_candidate in observed_candidates:
        key = candidate_key(observed_candidate)

        if key in seen:
            continue

        merged.append(observed_candidate)
        seen.add(key)

    return merged


def build_candidates(
    *,
    folder_analysis: dict[str, Any],
    issuer_taxonomy: dict[str, Any] | None,
) -> list[DocumentCandidate]:
    """Build merged issuer-scoped document candidates."""
    observed_candidates = parse_candidate_source(
        folder_analysis,
        require_related_terms=True,
    )

    if issuer_taxonomy is None:
        return observed_candidates

    if issuer_taxonomy.get("schema_version") != "1.0":
        raise Stage1InventoryEnrichmentError(
            'Issuer taxonomy schema_version must be "1.0".'
        )

    taxonomy_candidates = parse_candidate_source(
        issuer_taxonomy,
        require_related_terms=False,
    )

    return merge_candidates(
        taxonomy_candidates=taxonomy_candidates,
        observed_candidates=observed_candidates,
    )


def document_terms(
    candidate: DocumentCandidate,
) -> list[str]:
    """Return document-specific terms for one document type."""
    return [
        candidate.document_type,
        candidate.primary_recognition_term,
        *candidate.related_terms,
    ]


def match_candidate(
    *,
    row: dict[str, str],
    candidate: DocumentCandidate,
) -> CandidateMatch | None:
    """Return the highest-priority match for one candidate."""
    filename = (
        row.get("original_filename")
        or Path(row.get("current_path", "")).name
    )
    keywords = row.get("keywords", "")

    if any(
        contains_term(filename, term)
        for term in document_terms(candidate)
    ):
        return CandidateMatch(
            candidate,
            SOURCE_PRIORITY["filename"],
            "filename",
        )

    if contains_term(
        keywords,
        candidate.document_type,
    ):
        return CandidateMatch(
            candidate,
            SOURCE_PRIORITY["keywords"],
            "keywords",
        )

    if contains_term(
        keywords,
        candidate.primary_recognition_term,
    ):
        return CandidateMatch(
            candidate,
            SOURCE_PRIORITY["primary_recognition_term"],
            "primary_recognition_term",
        )

    if any(
        contains_term(keywords, term)
        for term in candidate.related_terms
    ):
        return CandidateMatch(
            candidate,
            SOURCE_PRIORITY["related_terms"],
            "related_terms",
        )

    return None


def select_unique_match(
    row: dict[str, str],
    candidates: list[DocumentCandidate],
) -> CandidateMatch | None:
    """Return a unique best document-type match."""
    matches = [
        match
        for candidate in candidates
        if (
            match := match_candidate(
                row=row,
                candidate=candidate,
            )
        )
        is not None
    ]

    if not matches:
        return None

    best_priority = min(
        match.priority
        for match in matches
    )
    best_matches = [
        match
        for match in matches
        if match.priority == best_priority
    ]

    unique_keys = {
        (
            normalize_document_name(
                match.candidate.issuer
            ),
            normalize_document_name(
                match.candidate.document_type
            ),
        )
        for match in best_matches
    }

    if len(unique_keys) != 1:
        return None

    return best_matches[0]


def select_unique_issuer(
    row: dict[str, str],
    candidates: list[DocumentCandidate],
) -> str:
    """Return one uniquely matched issuer."""
    filename = (
        row.get("original_filename")
        or Path(row.get("current_path", "")).name
    )
    folder_path = (
        row.get("folder")
        or str(Path(row.get("current_path", "")).parent)
    )
    keywords = row.get("keywords", "")

    issuer_names = sorted(
        {
            candidate.issuer
            for candidate in candidates
        },
        key=normalize_document_name,
    )

    source_values = {
        "filename": filename,
        "folder_path": folder_path,
        "keywords": keywords,
    }

    matches: list[IssuerMatch] = []

    for issuer in issuer_names:
        aliases = build_issuer_aliases(issuer)

        if not aliases:
            continue

        for source_name in (
            "filename",
            "folder_path",
            "keywords",
        ):
            source_value = source_values[source_name]

            if any(
                issuer_alias_matches(
                    source_value,
                    alias,
                )
                for alias in aliases
            ):
                matches.append(
                    IssuerMatch(
                        issuer=issuer,
                        priority=(
                            ISSUER_SOURCE_PRIORITY[
                                source_name
                            ]
                        ),
                        source=source_name,
                    )
                )
                break

    if not matches:
        return ""

    best_priority = min(
        match.priority
        for match in matches
    )
    best_matches = [
        match
        for match in matches
        if match.priority == best_priority
    ]

    normalized_matches = {
        normalize_document_name(match.issuer)
        for match in best_matches
    }

    if len(normalized_matches) != 1:
        return ""

    return best_matches[0].issuer


def select_row_enrichment(
    row: dict[str, str],
    candidates: list[DocumentCandidate],
    document_library: DocumentLibrary | None,
) -> RowEnrichment | None:
    """Return confident enrichment values for one row."""
    issuer = select_unique_issuer(
        row,
        candidates,
    )

    if not issuer:
        return None

    issuer_candidates = [
        candidate
        for candidate in candidates
        if normalize_document_name(candidate.issuer)
        == normalize_document_name(issuer)
    ]

    document_match = select_unique_match(
        row,
        issuer_candidates,
    )

    if document_match is None:
        return RowEnrichment(
            issuer=issuer,
        )

    candidate = document_match.candidate

    return RowEnrichment(
        issuer=issuer,
        document_type=candidate.document_type,
        canonical_document_type=(
            canonical_document_type_for(
                document_library=document_library,
                document_type=candidate.document_type,
            )
        ),
    )


def update_if_available(
    *,
    row: dict[str, str],
    fieldnames: list[str],
    field_name: str,
    value: str,
    overwrite: bool = False,
) -> bool:
    """Update one existing column with a safe value."""
    if field_name not in fieldnames:
        return False

    if not value:
        return False

    existing = row.get(field_name, "")

    if (
        existing
        and existing != value
        and not overwrite
    ):
        return False

    if existing == value:
        return False

    row[field_name] = value
    return True


def enrich_rows(
    *,
    rows: list[dict[str, str]],
    fieldnames: list[str],
    candidates: list[DocumentCandidate],
    document_library: DocumentLibrary | None,
    inspected_at: str,
) -> dict[str, Any]:
    """Enrich existing inventory rows in place."""
    enriched_rows = 0
    filesystem_only_rows = 0

    for row in rows:
        enrichment = select_row_enrichment(
            row,
            candidates,
            document_library,
        )

        if enrichment is None:
            update_if_available(
                row=row,
                fieldnames=fieldnames,
                field_name="extraction_status",
                value="filesystem_only",
                overwrite=True,
            )
            filesystem_only_rows += 1
            continue

        changed = False

        changed |= update_if_available(
            row=row,
            fieldnames=fieldnames,
            field_name="issuer",
            value=enrichment.issuer,
        )
        changed |= update_if_available(
            row=row,
            fieldnames=fieldnames,
            field_name="document_type",
            value=enrichment.document_type,
        )
        changed |= update_if_available(
            row=row,
            fieldnames=fieldnames,
            field_name="canonical_document_type",
            value=enrichment.canonical_document_type,
        )
        changed |= update_if_available(
            row=row,
            fieldnames=fieldnames,
            field_name="extraction_status",
            value="folder_knowledge_enriched",
            overwrite=True,
        )
        changed |= update_if_available(
            row=row,
            fieldnames=fieldnames,
            field_name="last_inspected_at",
            value=inspected_at,
            overwrite=True,
        )

        if changed:
            enriched_rows += 1

    return {
        "rows_enriched": enriched_rows,
        "filesystem_only_rows": filesystem_only_rows,
    }


def counter_string(
    counter: Counter[str],
) -> str:
    """Return a deterministic human-readable counter."""
    if not counter:
        return "none"

    return "; ".join(
        f"{name}: {counter[name]}"
        for name in sorted(
            counter,
            key=normalize_document_name,
        )
    )


def build_inventory_summary(
    rows: list[dict[str, str]],
    *,
    rows_enriched: int,
) -> dict[str, str | int]:
    """Build safe inventory summary fields."""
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
    unknown_files = sum(
        1
        for row in rows
        if not row.get("issuer", "").strip()
        and not row.get("document_type", "").strip()
    )

    return {
        "rows": len(rows),
        "files_enriched": rows_enriched,
        "issuer_counts": counter_string(
            issuer_counts
        ),
        "document_type_counts": counter_string(
            document_type_counts
        ),
        "unknown_files": unknown_files,
    }


def write_report(
    *,
    target_folder: Path,
    inventory_path: Path,
    report_path: Path,
    analysis: dict[str, Any],
    inventory_summary: dict[str, str | int],
) -> int:
    """Regenerate folder_report.txt with inventory summary."""
    report_data = dict(analysis)
    report_data["inventory_summary"] = inventory_summary

    report_text = build_folder_analysis_report(
        report_data,
        target_folder=target_folder,
        inventory_path=inventory_path,
    )

    report_path.parent.mkdir(
        parents=True,
        exist_ok=True,
    )
    report_path.write_text(
        report_text,
        encoding="utf-8",
    )

    return report_path.stat().st_size


def enrich_stage1_inventory(
    target_folder: Path,
    *,
    inventory_path: Path | None = None,
    folder_analysis_path: Path | None = None,
    issuer_taxonomy_path: Path | None = None,
    report_output_path: Path | None = None,
    orsi_brain_path: Path | None = None,
) -> dict[str, object]:
    """Enrich `_orsi/inventory.csv` from Stage-1 knowledge."""
    target = target_folder.expanduser().resolve()

    resolved_inventory_path = (
        inventory_path.expanduser().resolve()
        if inventory_path is not None
        else default_inventory_path(target)
    )
    resolved_folder_analysis_path = (
        folder_analysis_path.expanduser().resolve()
        if folder_analysis_path is not None
        else default_folder_analysis_path(target)
    )
    resolved_issuer_taxonomy_path = (
        issuer_taxonomy_path.expanduser().resolve()
        if issuer_taxonomy_path is not None
        else default_issuer_taxonomy_path(target)
    )
    resolved_report_path = (
        report_output_path.expanduser().resolve()
        if report_output_path is not None
        else default_report_path(target)
    )
    resolved_brain_path = (
        orsi_brain_path.expanduser().resolve()
        if orsi_brain_path is not None
        else DEFAULT_ORSI_BRAIN_PATH
    )

    rows, fieldnames = read_inventory(
        resolved_inventory_path
    )
    analysis = read_json_object(
        resolved_folder_analysis_path
    )
    issuer_taxonomy = read_optional_json_object(
        resolved_issuer_taxonomy_path
    )
    document_library = load_document_library(
        resolved_brain_path
    )
    candidates = build_candidates(
        folder_analysis=analysis,
        issuer_taxonomy=issuer_taxonomy,
    )
    inspected_at = utc_now_iso()

    enrichment_summary = enrich_rows(
        rows=rows,
        fieldnames=fieldnames,
        candidates=candidates,
        document_library=document_library,
        inspected_at=inspected_at,
    )

    inventory_changed = write_inventory_atomic(
        path=resolved_inventory_path,
        rows=rows,
        fieldnames=fieldnames,
    )

    inventory_summary = build_inventory_summary(
        rows,
        rows_enriched=int(
            enrichment_summary["rows_enriched"]
        ),
    )

    report_bytes = write_report(
        target_folder=target,
        inventory_path=resolved_inventory_path,
        report_path=resolved_report_path,
        analysis=analysis,
        inventory_summary=inventory_summary,
    )

    return {
        "target_folder": str(target),
        "inventory_path": str(
            resolved_inventory_path
        ),
        "folder_analysis_path": str(
            resolved_folder_analysis_path
        ),
        "issuer_taxonomy_path": str(
            resolved_issuer_taxonomy_path
        ),
        "issuer_taxonomy_loaded": (
            issuer_taxonomy is not None
        ),
        "report_output_path": str(
            resolved_report_path
        ),
        "orsi_brain_path": str(
            resolved_brain_path
        ),
        "document_library_loaded": (
            document_library is not None
        ),
        "inventory_changed": inventory_changed,
        "rows": len(rows),
        "rows_enriched": (
            enrichment_summary["rows_enriched"]
        ),
        "filesystem_only_rows": (
            enrichment_summary[
                "filesystem_only_rows"
            ]
        ),
        "unknown_files": (
            inventory_summary["unknown_files"]
        ),
        "report_bytes": report_bytes,
        "missing_enrichment_columns": sorted(
            ENRICHABLE_COLUMNS.difference(
                fieldnames
            )
        ),
    }


def parse_arguments() -> argparse.Namespace:
    """Parse command-line arguments."""
    parser = argparse.ArgumentParser(
        description=(
            "Enrich Stage-1 inventory "
            "from folder knowledge."
        )
    )
    parser.add_argument(
        "target_folder",
        type=Path,
        help=(
            "Target folder containing _orsi "
            "inventory and folder knowledge."
        ),
    )
    parser.add_argument(
        "--inventory",
        type=Path,
        default=None,
        help="Optional inventory CSV path.",
    )
    parser.add_argument(
        "--folder-analysis",
        type=Path,
        default=None,
        help=(
            "Optional folder_analysis_result.json path."
        ),
    )
    parser.add_argument(
        "--issuer-taxonomy",
        type=Path,
        default=None,
        help=(
            "Optional issuer_document_taxonomy.json path."
        ),
    )
    parser.add_argument(
        "--report-output",
        type=Path,
        default=None,
        help="Optional folder_report.txt output path.",
    )
    parser.add_argument(
        "--orsi-brain",
        type=Path,
        default=None,
        help=(
            "Optional Orsi Brain path containing "
            "the Document Library."
        ),
    )

    return parser.parse_args()


def main() -> int:
    """Run the Stage-1 inventory enrichment CLI."""
    arguments = parse_arguments()

    try:
        summary = enrich_stage1_inventory(
            arguments.target_folder,
            inventory_path=arguments.inventory,
            folder_analysis_path=(
                arguments.folder_analysis
            ),
            issuer_taxonomy_path=(
                arguments.issuer_taxonomy
            ),
            report_output_path=(
                arguments.report_output
            ),
            orsi_brain_path=arguments.orsi_brain,
        )
    except Exception as error:
        print(f"safe error: {error}")
        return 1

    print(
        f"target folder: "
        f"{summary['target_folder']}"
    )
    print(
        f"inventory path: "
        f"{summary['inventory_path']}"
    )
    print(
        f"issuer taxonomy loaded: "
        f"{summary['issuer_taxonomy_loaded']}"
    )
    print(
        f"folder report path: "
        f"{summary['report_output_path']}"
    )
    print(
        f"files enriched: "
        f"{summary['rows_enriched']}"
    )
    print(
        f"unknown files: "
        f"{summary['unknown_files']}"
    )
    print("success: Stage-1 inventory enriched")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())