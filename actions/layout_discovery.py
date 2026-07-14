"""
Universal first-page PDF layout discovery.

Purpose:
- Read embedded PDF text when available.
- Fall back to Tesseract OCR for scanned PDFs.
- Focus on the upper part of page 1.
- Remove changing values such as dates, amounts, and long numbers.
- Create a stable layout fingerprint.
- Group PDFs with similar first-page layouts.

This module does not rename, move, or delete files.
"""

from __future__ import annotations

from collections import Counter
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Iterable
import hashlib
import re
import subprocess
import unicodedata

import pypdfium2 as pdfium
from pypdf import PdfReader


DEFAULT_TESSERACT = Path("/opt/local/bin/tesseract")
DEFAULT_OCR_LANGUAGE = "deu+eng"

MIN_TEXT_LENGTH = 40
MAX_HEADER_LINES = 30
MAX_HEADER_CHARACTERS = 2_000
SIMHASH_BITS = 64


def read_embedded_first_page_text(pdf_path: Path) -> str:
    """Extract embedded text from page 1 without OCR."""
    try:
        reader = PdfReader(str(pdf_path))

        if not reader.pages:
            return ""

        return (reader.pages[0].extract_text() or "").strip()

    except Exception:
        return ""


def read_scanned_first_page_text(
    pdf_path: Path,
    *,
    tesseract_path: Path = DEFAULT_TESSERACT,
    language: str = DEFAULT_OCR_LANGUAGE,
) -> str:
    """
    OCR the upper portion of page 1.

    The upper portion usually contains the issuer, title, date,
    document number, address, and other layout-defining information.
    """
    if not tesseract_path.exists():
        return ""

    try:
        with TemporaryDirectory() as temporary_directory:
            image_path = Path(temporary_directory) / "page_1_header.png"

            pdf = pdfium.PdfDocument(str(pdf_path))

            if len(pdf) == 0:
                return ""

            page = pdf[0]
            image = page.render(scale=2).to_pil()

            width, height = image.size

            # Keep approximately the upper 60 percent of page 1.
            header_image = image.crop((0, 0, width, int(height * 0.60)))
            header_image.save(image_path)

            result = subprocess.run(
                [
                    str(tesseract_path),
                    str(image_path),
                    "stdout",
                    "-l",
                    language,
                    "--psm",
                    "6",
                ],
                capture_output=True,
                text=True,
                check=False,
            )

            if result.returncode != 0:
                return ""

            return result.stdout.strip()

    except Exception:
        return ""


def extract_first_page_text(
    pdf_path: Path,
    *,
    tesseract_path: Path = DEFAULT_TESSERACT,
    language: str = DEFAULT_OCR_LANGUAGE,
) -> tuple[str, str]:
    """
    Return first-page text and its source.

    Sources:
    - embedded
    - ocr
    - unreadable
    """
    embedded_text = read_embedded_first_page_text(pdf_path)

    if len(embedded_text.strip()) >= MIN_TEXT_LENGTH:
        return embedded_text, "embedded"

    ocr_text = read_scanned_first_page_text(
        pdf_path,
        tesseract_path=tesseract_path,
        language=language,
    )

    if len(ocr_text.strip()) >= MIN_TEXT_LENGTH:
        return ocr_text, "ocr"

    return "", "unreadable"


def normalize_layout_text(text: str) -> str:
    """
    Remove values that normally change between documents while retaining
    stable layout words such as issuer names and document headings.
    """
    text = unicodedata.normalize("NFKC", text).lower()

    lines = [
        re.sub(r"\s+", " ", line).strip()
        for line in text.splitlines()
        if line.strip()
    ]

    header = "\n".join(lines[:MAX_HEADER_LINES])
    header = header[:MAX_HEADER_CHARACTERS]

    # Email and web addresses.
    header = re.sub(r"\b[\w.+-]+@[\w.-]+\.\w+\b", " EMAIL ", header)
    header = re.sub(r"\bhttps?://\S+\b", " URL ", header)
    header = re.sub(r"\bwww\.\S+\b", " URL ", header)

    # German and ISO-style dates.
    header = re.sub(
        r"\b\d{1,2}[./-]\d{1,2}[./-](?:19|20)\d{2}\b",
        " DATE ",
        header,
    )
    header = re.sub(
        r"\b(?:19|20)\d{2}[./-]\d{1,2}[./-]\d{1,2}\b",
        " DATE ",
        header,
    )

    # Month/year references such as 06/2026.
    header = re.sub(
        r"\b(?:0?[1-9]|1[0-2])\s*/\s*(?:19|20)\d{2}\b",
        " MONTH_YEAR ",
        header,
    )

    # IBAN, BIC-like strings, customer numbers and long identifiers.
    header = re.sub(r"\bde[\s\d]{12,}\b", " IBAN ", header)
    header = re.sub(r"\b[a-z]{4}de[a-z0-9]{2,5}\b", " BIC ", header)
    header = re.sub(r"\b\d{5,}\b", " NUMBER ", header)

    # Monetary values.
    header = re.sub(
        r"[-+]?\d{1,3}(?:[.\s]\d{3})*,\d{2}\s*€?",
        " AMOUNT ",
        header,
    )

    # Standalone years and other changing numbers.
    header = re.sub(r"\b(?:19|20)\d{2}\b", " YEAR ", header)
    header = re.sub(r"\b\d+\b", " N ", header)

    # Remove punctuation noise while retaining words and placeholders.
    header = re.sub(r"[^a-zäöüß_\n ]+", " ", header)
    header = re.sub(r"[ \t]+", " ", header)
    header = re.sub(r"\n+", "\n", header)

    return header.strip()


def tokenize_layout(normalized_text: str) -> list[str]:
    """Return useful layout tokens."""
    tokens = re.findall(
        r"[a-zäöüß_]{3,}",
        normalized_text,
    )

    stopwords = {
        "und",
        "der",
        "die",
        "das",
        "den",
        "dem",
        "des",
        "von",
        "vom",
        "für",
        "mit",
        "auf",
        "aus",
        "bei",
        "eine",
        "einer",
        "einem",
        "seite",
        "page",
    }

    return [token for token in tokens if token not in stopwords]


def calculate_simhash(tokens: Iterable[str]) -> int:
    """
    Create a 64-bit similarity fingerprint.

    Similar layouts should produce fingerprints with a small Hamming distance.
    """
    token_counts = Counter(tokens)

    if not token_counts:
        return 0

    vector = [0] * SIMHASH_BITS

    for token, weight in token_counts.items():
        digest = hashlib.sha256(token.encode("utf-8")).digest()
        token_hash = int.from_bytes(digest[:8], byteorder="big")

        for bit_index in range(SIMHASH_BITS):
            bit_is_set = token_hash & (1 << bit_index)

            if bit_is_set:
                vector[bit_index] += weight
            else:
                vector[bit_index] -= weight

    fingerprint = 0

    for bit_index, value in enumerate(vector):
        if value >= 0:
            fingerprint |= 1 << bit_index

    return fingerprint


def hamming_distance(first: int, second: int) -> int:
    """Count differing bits between two fingerprints."""
    return (first ^ second).bit_count()


def inspect_pdf_layout(
    pdf_path: Path,
    *,
    tesseract_path: Path = DEFAULT_TESSERACT,
    language: str = DEFAULT_OCR_LANGUAGE,
) -> dict[str, object]:
    """Extract one PDF's layout evidence and fingerprint."""
    text, text_source = extract_first_page_text(
        pdf_path,
        tesseract_path=tesseract_path,
        language=language,
    )

    normalized_text = normalize_layout_text(text)
    tokens = tokenize_layout(normalized_text)
    fingerprint = calculate_simhash(tokens)

    if text_source == "embedded":
        confidence = "HIGH"
    elif text_source == "ocr":
        confidence = "LOW"
    else:
        confidence = "NONE"

    return {
        "file_path": str(pdf_path),
        "file_name": pdf_path.name,
        "text_source": text_source,
        "confidence": confidence,
        "normalized_header": normalized_text,
        "fingerprint": fingerprint,
        "fingerprint_hex": f"{fingerprint:016x}",
    }


def group_pdf_layouts(
    pdf_paths: Iterable[Path],
    *,
    similarity_threshold: int = 10,
    tesseract_path: Path = DEFAULT_TESSERACT,
    language: str = DEFAULT_OCR_LANGUAGE,
) -> list[dict[str, object]]:
    """
    Group PDFs by similar first-page layout.

    Lower similarity_threshold:
        stricter groups, more separate layouts.

    Higher similarity_threshold:
        broader groups, greater risk of mixing layouts.
    """
    groups: list[dict[str, object]] = []

    for pdf_path in sorted(pdf_paths):
        record = inspect_pdf_layout(
            pdf_path,
            tesseract_path=tesseract_path,
            language=language,
        )

        fingerprint = int(record["fingerprint"])

        if record["text_source"] == "unreadable":
            groups.append({
                "layout_id": f"UNREADABLE_{len(groups) + 1:03d}",
                "representative_fingerprint": fingerprint,
                "representative_file": str(pdf_path),
                "files": [record],
            })
            continue

        matched_group = None

        for group in groups:
            representative = int(group["representative_fingerprint"])

            if hamming_distance(fingerprint, representative) <= similarity_threshold:
                matched_group = group
                break

        if matched_group is None:
            groups.append({
                "layout_id": f"LAYOUT_{len(groups) + 1:03d}",
                "representative_fingerprint": fingerprint,
                "representative_file": str(pdf_path),
                "files": [record],
            })
        else:
            matched_group["files"].append(record)

    groups.sort(
        key=lambda group: len(group["files"]),
        reverse=True,
    )

    # Re-number after sorting by group size.
    for index, group in enumerate(groups, start=1):
        if not str(group["layout_id"]).startswith("UNREADABLE"):
            group["layout_id"] = f"LAYOUT_{index:03d}"

        group["file_count"] = len(group["files"])

    return groups


def discover_layouts_in_folder(
    folder: Path,
    *,
    similarity_threshold: int = 10,
    tesseract_path: Path = DEFAULT_TESSERACT,
    language: str = DEFAULT_OCR_LANGUAGE,
) -> list[dict[str, object]]:
    """Convenience function for discovering PDF layouts inside one folder."""
    folder = folder.expanduser().resolve()

    if not folder.exists():
        raise FileNotFoundError(f"Folder does not exist: {folder}")

    if not folder.is_dir():
        raise NotADirectoryError(f"Not a folder: {folder}")

    pdf_paths = [
        path
        for path in folder.rglob("*")
        if path.is_file()
        and path.suffix.lower() == ".pdf"
        and "_orsi" not in path.relative_to(folder).parts
    ]

    return group_pdf_layouts(
        pdf_paths,
        similarity_threshold=similarity_threshold,
        tesseract_path=tesseract_path,
        language=language,
    )