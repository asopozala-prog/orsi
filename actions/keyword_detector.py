"""
Universal keyword detection for Orsi.

Rules:
- Use folder-specific rules when available.
- Always keep a general fallback.
- Return evidence, not final classification.
- Never rename, move, or delete files.
"""

from __future__ import annotations

from collections.abc import Callable, Iterable
from pathlib import Path
from typing import Any
import re
import unicodedata


KEYWORD_STOPWORDS = {
    "aber",
    "als",
    "auf",
    "aus",
    "bei",
    "das",
    "dem",
    "den",
    "der",
    "des",
    "die",
    "ein",
    "eine",
    "einem",
    "einen",
    "einer",
    "für",
    "ihr",
    "ihre",
    "mit",
    "oder",
    "sehr",
    "und",
    "von",
    "vom",
    "zum",
    "zur",
}

GENERAL_PRIORITY_TERMS = {
    "abrechnung",
    "aktenzeichen",
    "antrag",
    "beitrag",
    "bescheid",
    "bestätigung",
    "bestaetigung",
    "bic",
    "iban",
    "kündigung",
    "kuendigung",
    "kundennummer",
    "kontoauszug",
    "krankenkasse",
    "mahnung",
    "mitteilung",
    "nachweis",
    "rechnung",
    "rechnungsnummer",
    "vertrag",
    "vertragsnummer",
    "versicherung",
}

MAX_KEYWORDS = 12

FolderRule = Callable[..., dict[str, Any] | Iterable[str] | None]


def normalize_text(value: str) -> str:
    """Normalize filename and document text for stable matching."""
    value = unicodedata.normalize("NFKC", value)
    value = value.replace("\x00", " ")
    value = value.lower()
    value = re.sub(r"[_\-]+", " ", value)
    value = re.sub(r"[^\wäöüß]+", " ", value)
    value = re.sub(r"\s+", " ", value)

    return value.strip()


def tokenize(value: str) -> list[str]:
    """Return useful general-purpose keyword tokens."""
    normalized = normalize_text(value)

    tokens = re.findall(
        r"[a-zäöüß0-9][a-zäöüß0-9]{2,}",
        normalized,
    )

    return [
        token
        for token in tokens
        if token not in KEYWORD_STOPWORDS
        and not token.isdigit()
    ]


def detect_general_keywords(
    *,
    text: str = "",
    filename: str = "",
    candidate_title: str = "",
    candidate_issuer: str = "",
) -> list[str]:
    """
    Detect general keywords without assuming folder knowledge.

    Priority:
    1. Known official-document terms.
    2. Candidate issuer/title words.
    3. Filename and first-page words.
    """
    combined = " ".join(
        [
            candidate_issuer,
            candidate_title,
            filename,
            text[:3_000],
        ]
    )

    tokens = tokenize(combined)
    keywords: list[str] = []

    for token in tokens:
        if token in GENERAL_PRIORITY_TERMS and token not in keywords:
            keywords.append(token)

    for source in (
        candidate_issuer,
        candidate_title,
        filename,
        text[:3_000],
    ):
        for token in tokenize(source):
            if token not in keywords:
                keywords.append(token)

            if len(keywords) >= MAX_KEYWORDS:
                return keywords

    return keywords[:MAX_KEYWORDS]


def run_folder_rules(
    folder_rules: FolderRule | Iterable[FolderRule] | None,
    *,
    text: str,
    filename: str,
    folder: Path | None,
) -> dict[str, Any]:
    """Run optional folder-specific rules safely."""
    if folder_rules is None:
        return {}

    rules = (
        list(folder_rules)
        if not callable(folder_rules)
        else [folder_rules]
    )

    merged: dict[str, Any] = {
        "keywords": [],
        "confidence": 0.0,
        "evidence": [],
    }

    for rule in rules:
        try:
            result = rule(
                text=text,
                filename=filename,
                folder=folder,
            )
        except Exception as error:
            merged["evidence"].append(
                f"folder rule failed: {error}"
            )
            continue

        if result is None:
            continue

        if isinstance(result, dict):
            for keyword in result.get("keywords", []):
                if keyword not in merged["keywords"]:
                    merged["keywords"].append(keyword)

            merged["confidence"] = max(
                merged["confidence"],
                float(result.get("confidence", 0.0)),
            )

            merged["evidence"].extend(
                str(item)
                for item in result.get("evidence", [])
            )

            for key in (
                "candidate_issuer",
                "candidate_title",
                "candidate_date",
            ):
                if result.get(key):
                    merged[key] = result[key]

        else:
            for keyword in result:
                keyword = str(keyword).strip()

                if keyword and keyword not in merged["keywords"]:
                    merged["keywords"].append(keyword)

    return merged


def detect_keywords(
    *,
    text: str = "",
    filename: str = "",
    folder: Path | None = None,
    candidate_title: str = "",
    candidate_issuer: str = "",
    folder_rules: FolderRule | Iterable[FolderRule] | None = None,
) -> dict[str, Any]:
    """
    Universal keyword entry point.

    Folder-specific rules are applied first.
    General fallback rules fill remaining gaps.
    """
    specific = run_folder_rules(
        folder_rules,
        text=text,
        filename=filename,
        folder=folder,
    )

    keywords: list[str] = []

    for keyword in specific.get("keywords", []):
        normalized = normalize_text(str(keyword))

        if normalized and normalized not in keywords:
            keywords.append(normalized)

    general_keywords = detect_general_keywords(
        text=text,
        filename=filename,
        candidate_title=candidate_title,
        candidate_issuer=candidate_issuer,
    )

    for keyword in general_keywords:
        if keyword not in keywords:
            keywords.append(keyword)

        if len(keywords) >= MAX_KEYWORDS:
            break

    confidence = float(specific.get("confidence", 0.0))

    if keywords and confidence == 0.0:
        confidence = 0.35

    return {
        "keywords": keywords[:MAX_KEYWORDS],
        "keywords_csv": "; ".join(keywords[:MAX_KEYWORDS]),
        "candidate_issuer": specific.get(
            "candidate_issuer",
            candidate_issuer,
        ),
        "candidate_title": specific.get(
            "candidate_title",
            candidate_title,
        ),
        "candidate_date": specific.get(
            "candidate_date",
            "",
        ),
        "confidence": round(min(confidence, 0.99), 2),
        "evidence": specific.get("evidence", []),
        "rule_source": (
            "folder_specific+general"
            if folder_rules is not None
            else "general"
        ),
    }