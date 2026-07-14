"""Build permanent Orsi page-level PDF evidence reports."""

from __future__ import annotations

import argparse
from collections import Counter
from dataclasses import dataclass
from math import log
from pathlib import Path

from actions.initialize_folder_knowledge_storage import (
    initialize_folder_knowledge_storage,
    validate_target_folder,
)
from actions.pdf_page_keyword_evidence import (
    PdfKeywordEvidence,
    RankedPageTerm,
    build_pdf_page_keyword_evidence,
    extract_bigrams,
    tokenize_text,
)
from shared.language import GERMAN_STOPWORDS
from shared.pdf_page_text import PdfTextDocument, read_pdf_pages


DEFAULT_LIMIT = 12
PHRASE_LIMIT = 10
MIN_REPEATED_DOCUMENTS = 2
MAX_COMMON_TOKEN_RATIO = 0.80


@dataclass(frozen=True)
class DocumentRecord:
    """Full-PDF text and keyword evidence for one file."""

    path: Path
    size_bytes: int
    text_document: PdfTextDocument
    keyword_evidence: PdfKeywordEvidence
    tokens: list[str]
    filename_tokens: set[str]


@dataclass(frozen=True)
class Corpus:
    """Folder-level token and phrase statistics."""

    documents: list[DocumentRecord]
    token_document_frequency: Counter[str]
    bigram_document_frequency: Counter[str]


def default_evidence_output_path(target_folder: Path) -> Path:
    """Return the default PDF page evidence path for a target folder."""
    return (
        target_folder.expanduser().resolve()
        / "_orsi"
        / "folder_knowledge"
        / "pdf_page_evidence.txt"
    )


def collect_pdf_paths(folder: Path) -> list[Path]:
    """Collect PDFs while ignoring underscore-prefixed internal folders."""
    folder = validate_target_folder(folder)
    pdf_paths: list[Path] = []

    for pdf_path in sorted(folder.rglob("*.pdf")):
        relative_parts = pdf_path.relative_to(folder).parts

        if any(part.startswith("_") for part in relative_parts[:-1]):
            continue

        pdf_paths.append(pdf_path)

    if not pdf_paths:
        raise RuntimeError(f"No PDFs found in: {folder}")

    return pdf_paths


def load_document(pdf_path: Path) -> DocumentRecord:
    """Read full PDF page text and build page-level evidence."""
    text_document = read_pdf_pages(pdf_path)
    keyword_evidence = build_pdf_page_keyword_evidence(
        text_document,
        stopwords=GERMAN_STOPWORDS,
    )
    all_text = "\n".join(
        page.text
        for page in text_document.pages
    )

    return DocumentRecord(
        path=pdf_path,
        size_bytes=pdf_path.stat().st_size,
        text_document=text_document,
        keyword_evidence=keyword_evidence,
        tokens=tokenize_text(
            all_text,
            stopwords=GERMAN_STOPWORDS,
        ),
        filename_tokens=set(
            tokenize_text(
                pdf_path.stem,
                stopwords=GERMAN_STOPWORDS,
            )
        ),
    )


def collect_documents(folder: Path) -> list[DocumentRecord]:
    """Build evidence records for every PDF in a folder."""
    return [
        load_document(pdf_path)
        for pdf_path in collect_pdf_paths(folder)
    ]


def build_corpus(documents: list[DocumentRecord]) -> Corpus:
    """Build document-frequency counters from complete PDF text."""
    token_document_frequency: Counter[str] = Counter()
    bigram_document_frequency: Counter[str] = Counter()

    for document in documents:
        token_document_frequency.update(set(document.tokens))
        bigram_document_frequency.update(set(extract_bigrams(document.tokens)))

    return Corpus(
        documents=documents,
        token_document_frequency=token_document_frequency,
        bigram_document_frequency=bigram_document_frequency,
    )


def rank_local_frequency(
    document: DocumentRecord,
    limit: int = DEFAULT_LIMIT,
) -> list[RankedPageTerm]:
    """Rank file-level tokens by local frequency."""
    counts = Counter(document.tokens)
    ranked = sorted(
        counts.items(),
        key=lambda item: (
            -item[1],
            item[0],
        ),
    )
    return [
        RankedPageTerm(token, float(count), count)
        for token, count in ranked[:limit]
    ]


def rank_tfidf(
    document: DocumentRecord,
    corpus: Corpus,
    limit: int = DEFAULT_LIMIT,
) -> list[RankedPageTerm]:
    """Rank file-level tokens by frequency and folder rarity."""
    counts = Counter(document.tokens)
    document_count = len(corpus.documents)
    scored: list[RankedPageTerm] = []

    for token, count in counts.items():
        document_frequency = corpus.token_document_frequency[token]
        score = count * log(
            (document_count + 1)
            / (document_frequency + 1)
        )
        scored.append(RankedPageTerm(token, score, count))

    scored.sort(
        key=lambda item: (
            -item.score,
            item.text,
        )
    )
    return scored[:limit]


def rank_orsi_experimental(
    document: DocumentRecord,
    corpus: Corpus,
    limit: int = DEFAULT_LIMIT,
) -> list[RankedPageTerm]:
    """Rank file-level tokens by frequency, rarity, filename, and length."""
    counts = Counter(document.tokens)
    document_count = len(corpus.documents)
    scored: list[RankedPageTerm] = []

    for token, local_count in counts.items():
        folder_count = corpus.token_document_frequency[token]
        document_ratio = folder_count / max(document_count, 1)

        if (
            document_ratio >= MAX_COMMON_TOKEN_RATIO
            and token not in document.filename_tokens
        ):
            continue

        local_score = min(local_count, 5) * 1.0
        rarity_score = log(
            (document_count + 1)
            / (folder_count + 1)
        ) + 1.0
        filename_score = 2.0 if token in document.filename_tokens else 0.0
        length_score = min(len(token) / 12, 1.5)
        score = (
            local_score
            + rarity_score
            + filename_score
            + length_score
        )
        scored.append(RankedPageTerm(token, score, local_count))

    scored.sort(
        key=lambda item: (
            -item.score,
            item.text,
        )
    )
    return scored[:limit]


def repeated_folder_tokens(
    corpus: Corpus,
    limit: int = DEFAULT_LIMIT,
) -> list[RankedPageTerm]:
    """Return filtered tokens that repeat across documents."""
    repeated = [
        RankedPageTerm(token, float(count), count)
        for token, count in corpus.token_document_frequency.items()
        if count >= MIN_REPEATED_DOCUMENTS
    ]
    repeated.sort(
        key=lambda item: (
            -item.count,
            item.text,
        )
    )
    return repeated[:limit]


def repeated_folder_bigrams(
    corpus: Corpus,
    limit: int = PHRASE_LIMIT,
) -> list[RankedPageTerm]:
    """Return bigrams that occur in at least two documents."""
    repeated = [
        RankedPageTerm(phrase, float(count), count)
        for phrase, count in corpus.bigram_document_frequency.items()
        if count >= MIN_REPEATED_DOCUMENTS
    ]
    repeated.sort(
        key=lambda item: (
            -item.count,
            item.text,
        )
    )
    return repeated[:limit]


def format_scored_terms(items: list[RankedPageTerm]) -> list[str]:
    """Format scored evidence rows."""
    if not items:
        return ["  - none"]

    return [
        f"  - {item.text} | score={item.score:.3f} | count={item.count}"
        for item in items
    ]


def format_page_markers(markers: list[str]) -> list[str]:
    """Format page marker rows."""
    if not markers:
        return ["  - none"]

    return [
        f"  - {marker}"
        for marker in markers
    ]


def append_page_sections(
    lines: list[str],
    document: DocumentRecord,
) -> None:
    """Append page-level evidence for one file."""
    for page in document.keyword_evidence.pages:
        lines.extend([
            f"PAGE {page.page_number}",
            f"TEXT SOURCE: {page.text_source}",
            f"TOKENS READ: {page.token_count}",
            "PAGE MARKERS:",
            *format_page_markers(page.page_markers),
            "KEYWORDS",
            *format_scored_terms(page.keywords),
            "REPEATED PHRASES",
            *format_scored_terms(page.phrases),
            "",
        ])


def build_evidence_report_from_documents(
    documents: list[DocumentRecord],
) -> str:
    """Build deterministic plain-text evidence from document records."""
    corpus = build_corpus(documents)
    lines: list[str] = [
        "=== FOLDER SUMMARY ===",
        f"PDFs read: {len(documents)}",
        "",
        "REPEATED TOKENS ACROSS DOCUMENTS",
        *format_scored_terms(repeated_folder_tokens(corpus)),
        "",
        "REPEATED BIGRAMS ACROSS DOCUMENTS",
        *format_scored_terms(repeated_folder_bigrams(corpus)),
    ]

    for document in documents:
        lines.extend([
            "",
            "----------------------------------------",
            f"FILE: {document.path.name}",
            f"SIZE BYTES: {document.size_bytes}",
            f"PAGE COUNT: {document.text_document.page_count}",
            "",
            "LOCAL FREQUENCY",
            *format_scored_terms(rank_local_frequency(document)),
            "",
            "TF-IDF",
            *format_scored_terms(rank_tfidf(document, corpus)),
            "",
            "ORSI EXPERIMENTAL",
            *format_scored_terms(rank_orsi_experimental(document, corpus)),
            "",
        ])
        append_page_sections(
            lines,
            document,
        )

    return "\n".join(lines).rstrip() + "\n"


def build_folder_pdf_evidence_report(
    target_folder: Path,
    output_path: Path | None = None,
) -> dict[str, object]:
    """Build and save a complete PDF page evidence report for a folder."""
    folder = validate_target_folder(target_folder)
    initialize_folder_knowledge_storage(folder)
    resolved_output_path = (
        output_path.expanduser().resolve()
        if output_path is not None
        else default_evidence_output_path(folder)
    )
    documents = collect_documents(folder)
    report = build_evidence_report_from_documents(documents)

    resolved_output_path.parent.mkdir(
        parents=True,
        exist_ok=True,
    )
    resolved_output_path.write_text(
        report,
        encoding="utf-8",
    )

    return {
        "target_folder": str(folder),
        "output_path": str(resolved_output_path),
        "pdf_count": len(documents),
        "page_count": sum(
            document.text_document.page_count
            for document in documents
        ),
        "output_bytes": resolved_output_path.stat().st_size,
    }


def parse_arguments() -> argparse.Namespace:
    """Parse command-line arguments."""
    parser = argparse.ArgumentParser(
        description="Create Orsi PDF page evidence for a target folder."
    )
    parser.add_argument(
        "target_folder",
        type=Path,
        help="Target folder containing PDFs to inspect read-only.",
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=None,
        help="Optional evidence output path.",
    )
    return parser.parse_args()


def main() -> int:
    """Build and save the permanent PDF evidence report."""
    arguments = parse_arguments()

    try:
        summary = build_folder_pdf_evidence_report(
            arguments.target_folder,
            arguments.output,
        )
    except Exception as error:
        print(f"safe error: {error}")
        return 1

    print(f"target folder: {summary['target_folder']}")
    print(f"evidence output: {summary['output_path']}")
    print(f"PDF count: {summary['pdf_count']}")
    print(f"page count: {summary['page_count']}")
    print(f"evidence byte size: {summary['output_bytes']}")
    print("success: PDF page evidence report saved")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
