"""
Universal logical-document boundary detector.

Purpose
-------
Detect when one PDF contains several separate letters/documents.

Examples:
- letter + attachment + another letter
- several scanned notices combined into one PDF
- invoice + receipt + unrelated letter

Method
------
For every page:

1. Read embedded text when available.
2. Otherwise OCR the upper part of the page once.
3. Detect restart signals:
   - sender/header appears again
   - new title
   - new greeting
   - date near the top
   - page numbering restarts at page 1
   - recipient/address-style block
4. Produce logical document page ranges.

This module does not modify the source PDF unless split_pdf() is called
explicitly.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass
from difflib import SequenceMatcher
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Any
import re
import subprocess
import unicodedata

import pypdfium2 as pdfium
from PIL import ImageOps
from pypdf import PdfReader, PdfWriter


TESSERACT_PATH = Path("/opt/local/bin/tesseract")
OCR_LANGUAGE = "deu+eng"

MIN_EMBEDDED_TEXT_LENGTH = 40
OCR_TOP_RATIO = 0.48

BOUNDARY_SCORE_THRESHOLD = 3.5


@dataclass
class PageEvidence:
    page_number: int
    text_source: str
    top_text: str
    normalized_top_text: str

    has_greeting: bool
    has_title: bool
    has_date: bool
    has_page_one_marker: bool
    has_address_pattern: bool
    has_organisation_pattern: bool
    has_attachment_marker: bool

    header_similarity_to_first_page: float


@dataclass
class BoundaryDecision:
    page_number: int
    is_new_document: bool
    score: float
    confidence: float
    reasons: list[str]


@dataclass
class LogicalDocument:
    document_number: int
    start_page: int
    end_page: int
    page_count: int
    boundary_confidence: float
    boundary_reasons: list[str]


def normalize_text(text: str) -> str:
    """Normalize OCR and embedded text for comparison."""
    text = unicodedata.normalize("NFKC", text).lower()
    text = text.replace("\x00", " ")
    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()


def read_embedded_page_text(
    reader: PdfReader,
    page_index: int,
) -> str:
    """Read embedded text from one PDF page."""
    try:
        return (reader.pages[page_index].extract_text() or "").strip()
    except Exception:
        return ""


def render_page_top(
    pdf_path: Path,
    page_index: int,
):
    """Render the upper portion of one PDF page for OCR."""
    document = pdfium.PdfDocument(str(pdf_path))
    page = document[page_index]

    image = page.render(scale=2).to_pil()
    image = ImageOps.grayscale(image)
    image = ImageOps.autocontrast(image)

    width, height = image.size

    return image.crop(
        (
            0,
            0,
            width,
            int(height * OCR_TOP_RATIO),
        )
    )


def ocr_page_top(
    pdf_path: Path,
    page_index: int,
) -> str:
    """Perform one OCR pass on the top part of one page."""
    if not TESSERACT_PATH.exists():
        return ""

    try:
        image = render_page_top(pdf_path, page_index)

        with TemporaryDirectory() as temporary_directory:
            image_path = Path(temporary_directory) / "page_top.png"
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


def get_page_top_text(
    pdf_path: Path,
    reader: PdfReader,
    page_index: int,
) -> tuple[str, str]:
    """
    Return page-top text and its source.

    Sources:
    - embedded
    - ocr
    - unreadable
    """
    embedded = read_embedded_page_text(reader, page_index)

    if len(embedded) >= MIN_EMBEDDED_TEXT_LENGTH:
        lines = [
            line.strip()
            for line in embedded.splitlines()
            if line.strip()
        ]

        # Limit analysis to the upper textual portion.
        return "\n".join(lines[:25]), "embedded"

    ocr_text = ocr_page_top(pdf_path, page_index)

    if ocr_text.strip():
        return ocr_text, "ocr"

    return "", "unreadable"


def text_similarity(first: str, second: str) -> float:
    """Compare two normalized top-page text samples."""
    if not first or not second:
        return 0.0

    return round(
        SequenceMatcher(
            None,
            first[:1_500],
            second[:1_500],
        ).ratio(),
        3,
    )


def detect_restart_signals(
    text: str,
) -> dict[str, bool]:
    """Detect common signs that a new letter begins."""
    normalized = normalize_text(text)

    greeting_patterns = [
        r"\bsehr geehrte[rn]?\b",
        r"\bguten tag\b",
        r"\bliebe[rn]?\b",
        r"\bdear\b",
    ]

    title_patterns = [
        r"\brechnung\b",
        r"\bbescheid\b",
        r"\bmahnung\b",
        r"\bvertrag\b",
        r"\bkonto[- ]?auszug\b",
        r"\bbeitrags(?:rechnung|bescheid|mitteilung)\b",
        r"\bbestätigung\b",
        r"\bbestaetigung\b",
        r"\binformation über\b",
        r"\bmitteilung\b",
        r"\bantrag\b",
        r"\bnachweis\b",
        r"\bentscheidung\b",
    ]

    date_patterns = [
        r"\b\d{1,2}\.\s*[a-zäöüß]+\s+(?:19|20)\d{2}\b",
        r"\b\d{1,2}\.\d{1,2}\.(?:19|20)\d{2}\b",
        r"\b(?:19|20)\d{2}-\d{2}-\d{2}\b",
    ]

    page_one_patterns = [
        r"\bseite\s*1(?:\s*/\s*\d+)?\b",
        r"\b1\s*/\s*\d+\b",
        r"\bpage\s*1(?:\s+of\s+\d+)?\b",
    ]

    address_patterns = [
        # German postal code and locality.
        r"\b\d{5}\s+[a-zäöüß][a-zäöüß .-]{2,}\b",
        # Typical recipient markers.
        r"\b(?:frau|herr|firma|an)\s+[a-zäöüß]",
    ]

    organisation_patterns = [
        r"\bkrankenkasse\b",
        r"\bversicherung\b",
        r"\bgmbh\b",
        r"\baktiengesellschaft\b",
        r"\bag\b",
        r"\bbank\b",
        r"\bsparkasse\b",
        r"\bfinanzamt\b",
        r"\bgericht\b",
        r"\bbehörde\b",
        r"\bbehoerde\b",
        r"\bkanzlei\b",
    ]

    attachment_patterns = [
        r"\banlage\b",
        r"\banhang\b",
        r"\bfortsetzung\b",
        r"\bappendix\b",
    ]

    return {
        "has_greeting": any(
            re.search(pattern, normalized)
            for pattern in greeting_patterns
        ),
        "has_title": any(
            re.search(pattern, normalized)
            for pattern in title_patterns
        ),
        "has_date": any(
            re.search(pattern, normalized)
            for pattern in date_patterns
        ),
        "has_page_one_marker": any(
            re.search(pattern, normalized)
            for pattern in page_one_patterns
        ),
        "has_address_pattern": any(
            re.search(pattern, normalized)
            for pattern in address_patterns
        ),
        "has_organisation_pattern": any(
            re.search(pattern, normalized)
            for pattern in organisation_patterns
        ),
        "has_attachment_marker": any(
            re.search(pattern, normalized)
            for pattern in attachment_patterns
        ),
    }


def analyze_page_evidence(
    pdf_path: Path,
) -> list[PageEvidence]:
    """Collect restart evidence for every page."""
    pdf_path = pdf_path.expanduser().resolve()

    if not pdf_path.exists():
        raise FileNotFoundError(f"PDF does not exist: {pdf_path}")

    if pdf_path.suffix.lower() != ".pdf":
        raise ValueError(f"Not a PDF: {pdf_path}")

    reader = PdfReader(str(pdf_path))

    if not reader.pages:
        return []

    page_records: list[tuple[str, str]] = []

    for page_index in range(len(reader.pages)):
        text, source = get_page_top_text(
            pdf_path,
            reader,
            page_index,
        )
        page_records.append((text, source))

    first_normalized = normalize_text(page_records[0][0])

    evidence: list[PageEvidence] = []

    for page_index, (text, source) in enumerate(page_records):
        normalized = normalize_text(text)
        signals = detect_restart_signals(text)

        evidence.append(
            PageEvidence(
                page_number=page_index + 1,
                text_source=source,
                top_text=text,
                normalized_top_text=normalized,
                header_similarity_to_first_page=text_similarity(
                    normalized,
                    first_normalized,
                ),
                **signals,
            )
        )

    return evidence


def score_boundary(
    current: PageEvidence,
    previous: PageEvidence,
) -> BoundaryDecision:
    """Score whether the current page starts a new logical document."""
    score = 0.0
    reasons: list[str] = []

    if current.has_greeting:
        score += 1.6
        reasons.append("new greeting detected")

    if current.has_title:
        score += 1.6
        reasons.append("document-title language detected")

    if current.has_page_one_marker:
        score += 1.8
        reasons.append("page numbering appears to restart at page 1")

    if current.has_address_pattern:
        score += 0.8
        reasons.append("recipient or address block detected")

    if current.has_date:
        score += 0.5
        reasons.append("new issue date detected near page top")

    if current.has_organisation_pattern:
        score += 0.5
        reasons.append("organisation header detected")

    if current.header_similarity_to_first_page >= 0.52:
        score += 0.8
        reasons.append("header resembles the first letter page")

    if current.has_attachment_marker:
        score -= 0.8
        reasons.append("attachment marker lowers boundary confidence")

    # A continuing page containing none of the major restart signals
    # should not become a boundary merely because a logo repeats.
    major_restart_count = sum([
        current.has_greeting,
        current.has_title,
        current.has_page_one_marker,
    ])

    if major_restart_count == 0:
        score -= 0.7
        reasons.append("no major document-restart signal detected")

    # If both pages look structurally similar and the current page has no
    # greeting/title reset, continuity is more likely.
    similarity_to_previous = text_similarity(
        current.normalized_top_text,
        previous.normalized_top_text,
    )

    if similarity_to_previous >= 0.72 and major_restart_count == 0:
        score -= 0.8
        reasons.append("page resembles the preceding page")

    is_new_document = score >= BOUNDARY_SCORE_THRESHOLD

    confidence = min(
        0.97,
        max(0.0, score / 5.5),
    )

    return BoundaryDecision(
        page_number=current.page_number,
        is_new_document=is_new_document,
        score=round(score, 2),
        confidence=round(confidence, 2),
        reasons=reasons,
    )


def detect_document_boundaries(
    pdf_path: Path,
) -> dict[str, Any]:
    """
    Detect logical documents inside one PDF.

    Returns:
        page evidence
        boundary decisions
        logical document page ranges
    """
    evidence = analyze_page_evidence(pdf_path)

    if not evidence:
        return {
            "file_path": str(pdf_path),
            "page_count": 0,
            "document_count": 0,
            "page_evidence": [],
            "boundaries": [],
            "documents": [],
        }

    boundary_decisions: list[BoundaryDecision] = []

    for index in range(1, len(evidence)):
        boundary_decisions.append(
            score_boundary(
                current=evidence[index],
                previous=evidence[index - 1],
            )
        )

    start_pages = [1]

    for decision in boundary_decisions:
        if decision.is_new_document:
            start_pages.append(decision.page_number)

    documents: list[LogicalDocument] = []

    for index, start_page in enumerate(start_pages):
        if index + 1 < len(start_pages):
            end_page = start_pages[index + 1] - 1
        else:
            end_page = len(evidence)

        if start_page == 1:
            confidence = 1.0
            reasons = ["first page always begins document 1"]
        else:
            matching_decision = next(
                decision
                for decision in boundary_decisions
                if decision.page_number == start_page
            )
            confidence = matching_decision.confidence
            reasons = matching_decision.reasons

        documents.append(
            LogicalDocument(
                document_number=index + 1,
                start_page=start_page,
                end_page=end_page,
                page_count=end_page - start_page + 1,
                boundary_confidence=confidence,
                boundary_reasons=reasons,
            )
        )

    return {
        "file_path": str(Path(pdf_path).expanduser().resolve()),
        "page_count": len(evidence),
        "document_count": len(documents),
        "page_evidence": [
            asdict(record)
            for record in evidence
        ],
        "boundaries": [
            asdict(decision)
            for decision in boundary_decisions
        ],
        "documents": [
            asdict(document)
            for document in documents
        ],
    }


def split_pdf(
    pdf_path: Path,
    output_directory: Path,
    *,
    filename_prefix: str | None = None,
) -> list[Path]:
    """
    Split a PDF according to detected logical boundaries.

    This must be called explicitly. Boundary detection alone is read-only.
    """
    pdf_path = pdf_path.expanduser().resolve()
    output_directory = output_directory.expanduser().resolve()

    detection = detect_document_boundaries(pdf_path)

    output_directory.mkdir(
        parents=True,
        exist_ok=True,
    )

    reader = PdfReader(str(pdf_path))
    created_files: list[Path] = []

    prefix = filename_prefix or pdf_path.stem

    for document in detection["documents"]:
        writer = PdfWriter()

        start_index = document["start_page"] - 1
        end_index = document["end_page"]

        for page_index in range(start_index, end_index):
            writer.add_page(reader.pages[page_index])

        output_path = (
            output_directory
            / f"{prefix}_document_{document['document_number']:02d}.pdf"
        )

        with output_path.open("wb") as output_file:
            writer.write(output_file)

        created_files.append(output_path)

    return created_files