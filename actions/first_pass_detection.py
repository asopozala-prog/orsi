"""
Fast first-pass detection for unknown document folders.

Purpose:
- Inspect page 1 only.
- Prefer embedded PDF text.
- Fall back to one OCR pass for scanned PDFs.
- Extract candidate title, issuer, dates, and document numbers.
- Produce a compact fingerprint for later grouping.

This module does not rename, move, delete, or classify files conclusively.
"""

from __future__ import annotations

from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Any
import hashlib
import re
import subprocess
import unicodedata

import pypdfium2 as pdfium
from PIL import Image, ImageOps
from pypdf import PdfReader


TESSERACT_PATH = Path("/opt/local/bin/tesseract")
OCR_LANGUAGE = "deu+eng"

MIN_EMBEDDED_TEXT_LENGTH = 50
MAX_TEXT_LENGTH = 6_000


def read_embedded_first_page(pdf_path: Path) -> str:
    """Read embedded text from page 1."""
    try:
        reader = PdfReader(str(pdf_path))

        if not reader.pages:
            return ""

        return (reader.pages[0].extract_text() or "").strip()

    except Exception:
        return ""


def render_first_page(pdf_path: Path) -> Image.Image:
    """Render page 1 for OCR."""
    document = pdfium.PdfDocument(str(pdf_path))

    if len(document) == 0:
        raise ValueError(f"PDF has no pages: {pdf_path}")

    page = document[0]
    return page.render(scale=2).to_pil().convert("RGB")


def ocr_first_page(pdf_path: Path) -> str:
    """
    Perform one OCR pass on page 1.

    This is intentionally cheaper than region-by-region deep analysis.
    """
    if not TESSERACT_PATH.exists():
        return ""

    try:
        image = render_first_page(pdf_path)
        image = ImageOps.grayscale(image)
        image = ImageOps.autocontrast(image)

        with TemporaryDirectory() as temporary_directory:
            image_path = Path(temporary_directory) / "page_1.png"
            image.save(image_path)

            result = subprocess.run(
                [
                    str(TESSERACT_PATH),
                    str(image_path),
                    "stdout",
                    "-l",
                    OCR_LANGUAGE,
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


def extract_first_page_text(pdf_path: Path) -> tuple[str, str]:
    """
    Return text and source.

    Sources:
    - embedded
    - ocr
    - unreadable
    """
    embedded = read_embedded_first_page(pdf_path)

    if len(embedded) >= MIN_EMBEDDED_TEXT_LENGTH:
        return embedded[:MAX_TEXT_LENGTH], "embedded"

    ocr_text = ocr_first_page(pdf_path)

    if ocr_text.strip():
        return ocr_text[:MAX_TEXT_LENGTH], "ocr"

    return "", "unreadable"


def normalize_text(text: str) -> str:
    """Normalize noisy OCR or embedded text."""
    text = unicodedata.normalize("NFKC", text)
    text = text.replace("\x00", " ")
    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r"\n{3,}", "\n\n", text)

    return text.strip()


def nonempty_lines(text: str) -> list[str]:
    """Return cleaned non-empty lines."""
    return [
        re.sub(r"\s+", " ", line).strip()
        for line in text.splitlines()
        if line.strip()
    ]


def looks_like_noise(line: str) -> bool:
    """Reject lines unlikely to be useful titles or issuer candidates."""
    if len(line) < 3:
        return True

    if len(line) > 180:
        return True

    if re.fullmatch(r"[\d\s.,:/€+\-]+", line):
        return True

    return False


def extract_candidate_title(text: str) -> str:
    """
    Estimate a title from early prominent-looking lines.

    This is only a candidate, not ground truth.
    """
    lines = nonempty_lines(text)[:20]

    title_terms = (
        "kontoauszug",
        "rechnung",
        "bescheid",
        "mahnung",
        "vertrag",
        "abrechnung",
        "bestätigung",
        "bestaetigung",
        "mitteilung",
        "antrag",
        "erklärung",
        "erklaerung",
        "nachweis",
        "übersicht",
        "uebersicht",
    )

    for line in lines:
        lower = line.lower()

        if any(term in lower for term in title_terms):
            return line

    candidates = [
        line
        for line in lines
        if not looks_like_noise(line)
        and 1 <= len(line.split()) <= 12
    ]

    if not candidates:
        return ""

    return max(
        candidates,
        key=lambda line: (
            sum(character.isupper() for character in line),
            -len(line),
        ),
    )


def extract_candidate_issuer(text: str, title: str) -> str:
    """
    Estimate an issuer from the first page header.

    No issuer vocabulary is hard-coded.
    """
    lines = nonempty_lines(text)[:15]

    organisation_terms = (
        "gmbh",
        "ag",
        "krankenkasse",
        "versicherung",
        "finanzamt",
        "bank",
        "sparkasse",
        "gericht",
        "behörde",
        "behoerde",
        "amt",
        "kanzlei",
        "verein",
        "stiftung",
        "kasse",
    )

    for line in lines:
        if line == title or looks_like_noise(line):
            continue

        lower = line.lower()

        if any(term in lower for term in organisation_terms):
            return line

    for line in lines:
        if line == title or looks_like_noise(line):
            continue

        words = line.split()

        if 1 <= len(words) <= 8:
            return line

    return ""


def extract_date_candidates(text: str) -> list[str]:
    """Extract probable dates and periods from page 1."""
    patterns = [
        r"\b\d{1,2}\.\d{1,2}\.(?:19|20)\d{2}\b",
        r"\b(?:19|20)\d{2}-\d{2}-\d{2}\b",
        r"\b(?:0[1-9]|1[0-2])/(?:19|20)\d{2}\b",
        r"\b(?:19|20)\d{2}\b",
    ]

    values: list[str] = []

    for pattern in patterns:
        for match in re.findall(pattern, text):
            if match not in values:
                values.append(match)

    return values[:12]


def extract_document_number_candidates(text: str) -> list[str]:
    """Extract labelled official reference numbers."""
    labels = (
        "aktenzeichen",
        "kundennummer",
        "versichertennummer",
        "vertragsnummer",
        "rechnungsnummer",
        "vorgangsnummer",
        "geschäftszeichen",
        "geschaeftszeichen",
        "belegnummer",
        "bescheidnummer",
        "nummer",
        "nr.",
    )

    label_pattern = "|".join(re.escape(label) for label in labels)

    matches = re.findall(
        rf"(?:{label_pattern})\s*[:#]?\s*([A-Z0-9][A-Z0-9./_-]{{3,}})",
        text,
        flags=re.IGNORECASE,
    )

    unique: list[str] = []

    for value in matches:
        cleaned = value.strip(" .,:;")

        if cleaned not in unique:
            unique.append(cleaned)

    return unique[:10]


def build_text_fingerprint(
    issuer: str,
    title: str,
    text: str,
) -> str:
    """
    Create a stable compact fingerprint for later grouping.

    Changing dates, amounts, and long identifiers are removed first.
    """
    source = "\n".join([
        issuer,
        title,
        "\n".join(nonempty_lines(text)[:25]),
    ]).lower()

    source = re.sub(
        r"\b\d{1,2}\.\d{1,2}\.(?:19|20)\d{2}\b",
        " DATE ",
        source,
    )
    source = re.sub(r"\b(?:19|20)\d{2}\b", " YEAR ", source)
    source = re.sub(r"\b\d{5,}\b", " NUMBER ", source)
    source = re.sub(
        r"\d{1,3}(?:\.\d{3})*,\d{2}\s*€?",
        " AMOUNT ",
        source,
    )
    source = re.sub(r"\s+", " ", source).strip()

    return hashlib.sha256(
        source.encode("utf-8")
    ).hexdigest()[:20]


def detect_pdf_first_pass(pdf_path: Path) -> dict[str, Any]:
    """Run the fast first-pass detector on one PDF."""
    pdf_path = pdf_path.expanduser().resolve()

    if not pdf_path.exists():
        raise FileNotFoundError(f"File does not exist: {pdf_path}")

    if pdf_path.suffix.lower() != ".pdf":
        raise ValueError(f"Not a PDF: {pdf_path}")

    text, text_source = extract_first_page_text(pdf_path)
    text = normalize_text(text)

    candidate_title = extract_candidate_title(text)
    candidate_issuer = extract_candidate_issuer(
        text,
        candidate_title,
    )

    date_candidates = extract_date_candidates(text)
    number_candidates = extract_document_number_candidates(text)

    if text_source == "embedded":
        confidence = "HIGH"
    elif text_source == "ocr":
        confidence = "MEDIUM"
    else:
        confidence = "NONE"

    return {
        "file_path": str(pdf_path),
        "file_name": pdf_path.name,
        "text_source": text_source,
        "first_pass_confidence": confidence,
        "candidate_issuer": candidate_issuer,
        "candidate_title": candidate_title,
        "date_candidates": date_candidates,
        "document_number_candidates": number_candidates,
        "text_fingerprint": build_text_fingerprint(
            candidate_issuer,
            candidate_title,
            text,
        ) if text else "",
        "first_page_text": text,
    }