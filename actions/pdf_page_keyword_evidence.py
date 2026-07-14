"""Build generic page-level keyword evidence from page-preserved PDF text."""

from __future__ import annotations

from collections import Counter
from dataclasses import dataclass
import re
import unicodedata

from shared.pdf_page_text import PdfTextDocument


MIN_TOKEN_LENGTH = 3
MAX_TOKEN_LENGTH = 50

TOKEN_PATTERN = re.compile(
    r"[^\W_]+",
    flags=re.UNICODE,
)
NUMBER_PATTERN = re.compile(
    r"^\d+$"
)
IDENTIFIER_PATTERN = re.compile(
    r"^(?=.*\d)(?=.*[A-Za-z])[A-Za-z0-9./_-]{7,}$"
)
PAGE_MARKER_PATTERNS = [
    re.compile(
        r"\bseite\s+\d+(?:\s+von\s+\d+|/\d+)?\b",
        flags=re.IGNORECASE,
    ),
    re.compile(
        r"\bpage\s+\d+(?:\s+of\s+\d+)?\b",
        flags=re.IGNORECASE,
    ),
    re.compile(
        r"\b\d+\s*/\s*\d+\b",
        flags=re.IGNORECASE,
    ),
]


@dataclass(frozen=True)
class RankedPageTerm:
    """A ranked page-level term or phrase."""

    text: str
    score: float
    count: int


@dataclass(frozen=True)
class PdfPageEvidence:
    """Compact identification evidence for one PDF page."""

    page_number: int
    text_source: str
    token_count: int
    keywords: list[RankedPageTerm]
    phrases: list[RankedPageTerm]
    page_markers: list[str]


@dataclass(frozen=True)
class PdfKeywordEvidence:
    """Compact page-level identification evidence for one PDF."""

    file_path: str
    page_count: int
    pages: list[PdfPageEvidence]


def normalize_text(value: str) -> str:
    """Normalize text for generic token extraction."""
    value = unicodedata.normalize(
        "NFKC",
        value,
    )
    value = value.replace(
        "\x00",
        " ",
    )
    value = value.lower()
    value = re.sub(
        r"[_-]+",
        " ",
        value,
    )
    value = re.sub(
        r"\s+",
        " ",
        value,
    )
    return value.strip()


def token_shape_is_useful(token: str) -> bool:
    """Reject pure numbers, identifiers, and malformed OCR fragments."""
    if len(token) < MIN_TOKEN_LENGTH:
        return False

    if len(token) > MAX_TOKEN_LENGTH:
        return False

    if NUMBER_PATTERN.fullmatch(token):
        return False

    if IDENTIFIER_PATTERN.fullmatch(token):
        return False

    alphabetic_count = sum(
        character.isalpha()
        for character in token
    )

    if alphabetic_count < 2:
        return False

    if len(token) >= 8:
        unique_ratio = len(set(token)) / len(token)

        if unique_ratio < 0.25:
            return False

    return True


def tokenize_text(
    value: str,
    *,
    stopwords: set[str] | frozenset[str],
) -> list[str]:
    """Tokenize text with caller-supplied language stopwords."""
    normalized = normalize_text(value)

    return [
        token
        for token in TOKEN_PATTERN.findall(normalized)
        if token not in stopwords
        and token_shape_is_useful(token)
    ]


def extract_bigrams(tokens: list[str]) -> list[str]:
    """Return adjacent two-token phrases."""
    phrases: list[str] = []

    for index in range(len(tokens) - 1):
        first = tokens[index]
        second = tokens[index + 1]

        if first == second:
            continue

        phrases.append(f"{first} {second}")

    return phrases


def rank_values(
    values: list[str],
    limit: int,
) -> list[RankedPageTerm]:
    """Rank values by local frequency with deterministic tie-breaking."""
    counts = Counter(values)
    ranked = sorted(
        counts.items(),
        key=lambda item: (
            -item[1],
            item[0],
        ),
    )
    return [
        RankedPageTerm(
            text=text,
            score=float(count),
            count=count,
        )
        for text, count in ranked[:limit]
    ]


def detect_page_markers(text: str) -> list[str]:
    """Return literal page-number markers found in text."""
    markers: list[str] = []

    for pattern in PAGE_MARKER_PATTERNS:
        for match in pattern.finditer(text):
            marker = re.sub(
                r"\s+",
                " ",
                match.group(0),
            ).strip()

            if marker not in markers:
                markers.append(marker)

    return markers


def build_pdf_page_keyword_evidence(
    document: PdfTextDocument,
    *,
    stopwords: set[str] | frozenset[str],
    keyword_limit: int = 12,
    phrase_limit: int = 10,
) -> PdfKeywordEvidence:
    """Build compact page-level keyword evidence from page text."""
    pages: list[PdfPageEvidence] = []

    for page in document.pages:
        tokens = tokenize_text(
            page.text,
            stopwords=stopwords,
        )
        phrases = extract_bigrams(tokens)

        pages.append(
            PdfPageEvidence(
                page_number=page.page_number,
                text_source=page.text_source,
                token_count=len(tokens),
                keywords=rank_values(
                    tokens,
                    keyword_limit,
                ),
                phrases=rank_values(
                    phrases,
                    phrase_limit,
                ),
                page_markers=detect_page_markers(page.text),
            )
        )

    return PdfKeywordEvidence(
        file_path=document.file_path,
        page_count=document.page_count,
        pages=pages,
    )
