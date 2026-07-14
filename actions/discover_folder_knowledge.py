"""
Folder Knowledge Discovery

Purpose:
    Discover recurring knowledge inside an unknown folder.

This module never assumes issuers, document types or layouts.
It observes them.

Pipeline

Folder
    ↓
First Pass Detection
    ↓
Collect observations
    ↓
Group recurring evidence
    ↓
Folder Knowledge
"""

from __future__ import annotations

from collections import Counter, defaultdict
from pathlib import Path
from typing import Any

from actions.first_pass_detection import detect_pdf_first_pass


def discover_folder_knowledge(
    folder: Path,
) -> dict[str, Any]:

    folder = folder.expanduser().resolve()

    if not folder.exists():
        raise FileNotFoundError(folder)

    pdfs = sorted(folder.rglob("*.pdf"))

    observations = []

    issuer_counter = Counter()
    title_counter = Counter()
    fingerprint_counter = Counter()

    issuer_examples = defaultdict(list)
    title_examples = defaultdict(list)

    unreadable = []

    for pdf in pdfs:

        result = detect_pdf_first_pass(pdf)

        observations.append(result)

        if result["text_source"] == "unreadable":
            unreadable.append(pdf.name)

        issuer = result["candidate_issuer"].strip()

        if issuer:
            issuer_counter[issuer] += 1

            if len(issuer_examples[issuer]) < 5:
                issuer_examples[issuer].append(pdf.name)

        title = result["candidate_title"].strip()

        if title:
            title_counter[title] += 1

            if len(title_examples[title]) < 5:
                title_examples[title].append(pdf.name)

        fingerprint = result["text_fingerprint"]

        if fingerprint:
            fingerprint_counter[fingerprint] += 1

    return {

        "pdf_count": len(pdfs),

        "unreadable_count": len(unreadable),

        "candidate_issuers": [

            {
                "issuer": issuer,
                "count": count,
                "examples": issuer_examples[issuer],
            }

            for issuer, count
            in issuer_counter.most_common()

        ],

        "candidate_titles": [

            {
                "title": title,
                "count": count,
                "examples": title_examples[title],
            }

            for title, count
            in title_counter.most_common()

        ],

        "fingerprints": [

            {
                "fingerprint": fp,
                "count": count,
            }

            for fp, count
            in fingerprint_counter.most_common()

        ],

        "unreadable_examples": unreadable[:20],

        "observations": observations,
    }