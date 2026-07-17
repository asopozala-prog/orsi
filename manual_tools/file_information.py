"""Read-only File Information manual tool for managed Orsi folders."""

from __future__ import annotations

import csv
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any


FOLDER_IDENTITY_PATH = Path("_orsi") / "folder_identity.json"
MAIN_INVENTORY_PATH = Path("_orsi") / "inventory.csv"
ORSI_SPLIT_INVENTORY_PATH = Path("_orsi") / "split_documents" / "inventory.csv"
SPLIT_INVENTORY_PATH = Path("split_documents") / "inventory.csv"
PAGE_EVIDENCE_PATH = (
    Path("_orsi")
    / "folder_knowledge"
    / "pdf_page_evidence.txt"
)


class FileInformationError(RuntimeError):
    """Raised when read-only file information cannot be resolved safely."""


@dataclass(frozen=True)
class InventoryCandidate:
    """One inventory row candidate and its source metadata."""

    row: dict[str, str]
    inventory_path: Path
    inventory_source: str
    match_strategy: str
    match_rank: int


def file_information(selected_file_path: Path) -> dict[str, Any]:
    """Return read-only information about one selected managed-folder file."""
    selected = selected_file_path.expanduser().resolve()

    if not selected.exists():
        raise FileNotFoundError(f"Selected file does not exist: {selected}")

    if not selected.is_file():
        raise FileInformationError(f"Selected path is not a file: {selected}")

    managed_folder = find_managed_folder(selected)
    candidate = find_inventory_candidate(
        selected_file=selected,
        managed_folder=managed_folder,
    )
    row = candidate.row if candidate is not None else {}
    original_filename = value_or_none(row.get("original_filename"))
    evidence = read_pdf_page_evidence(
        managed_folder=managed_folder,
        original_filename=original_filename,
    )

    return {
        "selected_file_path": str(selected),
        "managed_folder": str(managed_folder),
        "filesystem": {
            "current_filename": selected.name,
            "current_path": str(selected),
            "size_bytes": selected.stat().st_size,
        },
        "inventory_match": (
            {
                "inventory_path": str(candidate.inventory_path),
                "inventory_source": candidate.inventory_source,
                "match_strategy": candidate.match_strategy,
            }
            if candidate is not None
            else None
        ),
        "inventory": {
            "original_filename": original_filename,
            "page_count": value_or_none(row.get("page_count")),
            "issuer": value_or_none(row.get("issuer")),
            "document_type": value_or_none(row.get("document_type")),
        },
        "ocr_page_evidence": evidence,
    }


def value_or_none(value: object) -> object | None:
    """Return stripped strings or None for unavailable values."""
    if value is None:
        return None

    if isinstance(value, str):
        stripped = value.strip()
        return stripped if stripped else None

    return value


def find_managed_folder(selected_file: Path) -> Path:
    """Find the nearest ancestor containing Orsi's folder identity."""
    for folder in selected_file.parents:
        if (folder / FOLDER_IDENTITY_PATH).is_file():
            return folder

    raise FileInformationError(
        "File Information is available only inside folders already managed by Orsi."
    )


def inventory_paths(managed_folder: Path) -> list[tuple[Path, str]]:
    """Return supported inventory paths in read order."""
    return [
        (managed_folder / MAIN_INVENTORY_PATH, "main_inventory"),
        (managed_folder / ORSI_SPLIT_INVENTORY_PATH, "orsi_split_inventory"),
        (managed_folder / SPLIT_INVENTORY_PATH, "split_inventory"),
    ]


def read_inventory(path: Path) -> list[dict[str, str]]:
    """Read one CSV inventory if it exists."""
    if not path.is_file():
        return []

    with path.open("r", newline="", encoding="utf-8") as input_file:
        reader = csv.DictReader(input_file)
        return [
            {
                key: value or ""
                for key, value in row.items()
                if key is not None
            }
            for row in reader
        ]


def find_inventory_candidate(
    *,
    selected_file: Path,
    managed_folder: Path,
) -> InventoryCandidate | None:
    """Find the canonical inventory row using exact-priority matching."""
    candidates: list[InventoryCandidate] = []

    for inventory_path, inventory_source in inventory_paths(managed_folder):
        for row in read_inventory(inventory_path):
            match = match_inventory_row(
                row=row,
                selected_file=selected_file,
            )

            if match is None:
                continue

            strategy, rank = match
            candidates.append(
                InventoryCandidate(
                    row=row,
                    inventory_path=inventory_path,
                    inventory_source=inventory_source,
                    match_strategy=strategy,
                    match_rank=rank,
                )
            )

    if not candidates:
        return None

    candidates.sort(
        key=lambda item: (
            item.match_rank,
            str(item.inventory_path),
        )
    )
    return candidates[0]


def match_inventory_row(
    *,
    row: dict[str, str],
    selected_file: Path,
) -> tuple[str, int] | None:
    """Return the first exact match strategy and rank for one row."""
    selected_text = str(selected_file)
    selected_name = selected_file.name

    current_path = row.get("current_path", "").strip()
    if current_path and path_text_equal(current_path, selected_text):
        return "current_path", 1

    logical_source_path = row.get("logical_source_path", "").strip()
    if logical_source_path and path_text_equal(logical_source_path, selected_text):
        return "logical_source_path", 2

    original_filename = row.get("original_filename", "").strip()
    if original_filename and original_filename == selected_name:
        return "original_filename", 3

    for field_name in ("current_path", "logical_source_path", "original_filename"):
        field_value = row.get(field_name, "").strip()
        if field_value and Path(field_value).name == selected_name:
            return "filename", 4

    return None


def path_text_equal(left: str, right: str) -> bool:
    """Compare paths exactly after normal filesystem expansion."""
    try:
        return str(Path(left).expanduser().resolve()) == str(
            Path(right).expanduser().resolve()
        )
    except OSError:
        return left == right


def read_pdf_page_evidence(
    *,
    managed_folder: Path,
    original_filename: str | None,
) -> dict[str, object | None]:
    """Return existing OCR-produced evidence for the original file."""
    evidence_path = managed_folder / PAGE_EVIDENCE_PATH

    if original_filename is None or not evidence_path.is_file():
        return {
            "evidence_path": str(evidence_path),
            "original_filename": original_filename,
            "section_text": None,
            "page_markers": None,
            "keywords": None,
            "repeated_phrases": None,
            "page_level_evidence": None,
        }

    report_text = evidence_path.read_text(encoding="utf-8")
    section_text = evidence_section_for_file(report_text, original_filename)

    if section_text is None:
        return {
            "evidence_path": str(evidence_path),
            "original_filename": original_filename,
            "section_text": None,
            "page_markers": None,
            "keywords": None,
            "repeated_phrases": None,
            "page_level_evidence": None,
        }

    return {
        "evidence_path": str(evidence_path),
        "original_filename": original_filename,
        "section_text": section_text,
        "page_markers": extract_section_values(section_text, "PAGE MARKERS:"),
        "keywords": extract_section_values(section_text, "KEYWORDS"),
        "repeated_phrases": extract_section_values(section_text, "REPEATED PHRASES"),
        "page_level_evidence": extract_page_sections(section_text),
    }


def evidence_section_for_file(
    report_text: str,
    original_filename: str,
) -> str | None:
    """Return the exact report section for one FILE block."""
    pattern = re.compile(
        r"(?ms)^----------------------------------------\n"
        r"FILE: (?P<filename>.+?)\n"
        r"(?P<body>.*?)(?=^----------------------------------------\n|\Z)"
    )

    for match in pattern.finditer(report_text):
        if match.group("filename").strip() == original_filename:
            return match.group(0).strip()

    return None


def extract_section_values(section_text: str, heading: str) -> list[str]:
    """Extract bullet rows below a repeated heading from an evidence section."""
    values: list[str] = []
    lines = section_text.splitlines()

    for index, line in enumerate(lines):
        if line.strip() != heading:
            continue

        for value_line in lines[index + 1:]:
            stripped = value_line.strip()

            if not stripped:
                break

            if stripped in {
                "PAGE MARKERS:",
                "KEYWORDS",
                "REPEATED PHRASES",
                "LOCAL FREQUENCY",
                "TF-IDF",
                "ORSI EXPERIMENTAL",
            } or stripped.startswith("PAGE "):
                break

            if stripped.startswith("- "):
                value = stripped[2:].strip()
                if value != "none":
                    values.append(value)

    return values


def extract_page_sections(section_text: str) -> list[dict[str, object]]:
    """Extract existing page-level evidence blocks from a FILE section."""
    pages: list[dict[str, object]] = []
    page_pattern = re.compile(
        r"(?ms)^PAGE (?P<number>\d+)\n(?P<body>.*?)(?=^PAGE \d+\n|\Z)"
    )

    for match in page_pattern.finditer(section_text):
        body = match.group("body")
        pages.append(
            {
                "page_number": int(match.group("number")),
                "text_source": line_value(body, "TEXT SOURCE:"),
                "tokens_read": parse_int(line_value(body, "TOKENS READ:")),
                "page_markers": extract_section_values(body, "PAGE MARKERS:"),
                "keywords": extract_section_values(body, "KEYWORDS"),
                "repeated_phrases": extract_section_values(
                    body,
                    "REPEATED PHRASES",
                ),
            }
        )

    return pages


def line_value(text: str, prefix: str) -> str | None:
    """Return the value after a one-line prefix."""
    for line in text.splitlines():
        if line.startswith(prefix):
            return line[len(prefix):].strip() or None
    return None


def parse_int(value: str | None) -> int | None:
    """Parse an integer or return None."""
    if value is None:
        return None

    try:
        return int(value)
    except ValueError:
        return None
