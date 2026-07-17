"""Build the Gemini prompt for issuer document taxonomy generation."""

from __future__ import annotations

import json
from typing import Any


def _validate_issuers(
    issuers: list[dict[str, str]],
) -> list[dict[str, str]]:
    """Validate and normalize issuer input for prompt generation."""
    if not isinstance(issuers, list) or not issuers:
        raise ValueError(
            "issuers must be a non-empty list."
        )

    normalized: list[dict[str, str]] = []

    for index, issuer in enumerate(issuers):
        if not isinstance(issuer, dict):
            raise ValueError(
                f"issuers[{index}] must be an object."
            )

        name = issuer.get("issuer")
        category = issuer.get("issuer_category")

        if not isinstance(name, str) or not name.strip():
            raise ValueError(
                f"issuers[{index}].issuer must be a non-empty string."
            )

        if not isinstance(category, str) or not category.strip():
            raise ValueError(
                f"issuers[{index}].issuer_category must be a non-empty string."
            )

        normalized.append(
            {
                "issuer": name.strip(),
                "issuer_category": category.strip(),
            }
        )

    return normalized


def build_issuer_document_taxonomy_prompt(
    issuers: list[dict[str, str]],
) -> str:
    """Build a strict issuer-document-taxonomy prompt."""
    normalized_issuers = _validate_issuers(issuers)

    issuer_input = json.dumps(
        normalized_issuers,
        ensure_ascii=False,
        indent=2,
    )

    return (
        "Issuer Document Taxonomy Generator\n\n"
        "Context\n\n"
        "You are building a knowledge library of official and commercial "
        "documents commonly used in Germany.\n\n"
        "The purpose of this library is document recognition, document "
        "classification, and retrieval.\n\n"
        "Task\n\n"
        "Given the names and organization types of German issuers, "
        "reconstruct the document types genuinely associated with each "
        "issuer.\n\n"
        "Use your pretrained knowledge of German organizations and their "
        "real-world document ecosystems.\n\n"
        "Do not limit the taxonomy to document types already observed in "
        "the current folder.\n\n"
        "Do not invent document types.\n"
        "Do not create plausible examples.\n\n"
        "Only include document types that are commonly known for the issuer "
        "or, when issuer-specific knowledge is limited, for this type of "
        "German organization.\n\n"
        "Always search in this order:\n\n"
        "1. Issuer-specific knowledge\n"
        "2. Organization-type knowledge\n"
        "3. General German administrative or commercial practice\n\n"
        "Only proceed to the next level when the previous level is "
        "insufficient.\n\n"
        "For every document type provide only:\n\n"
        "- document_type: the German document name\n"
        "- primary_recognition_term: the single strongest German word, "
        "phrase, official title, field label, or standardized identifier "
        "that most reliably distinguishes this document type\n\n"
        "Choose exactly one primary recognition term.\n"
        "Do not list multiple keywords.\n\n"
        "Output rules\n\n"
        "- Use German document names.\n"
        "- Use German recognition terms.\n"
        "- Prefer official document titles when they uniquely identify the "
        "document.\n"
        "- If no unique title exists, use the strongest identifying German "
        "field label or legal term.\n"
        "- Do not explain the documents.\n"
        "- Do not describe layouts.\n"
        "- Do not list dates.\n"
        "- Do not list document numbers.\n"
        "- Do not list additional keywords.\n"
        "- Do not generate examples unsupported by pretrained knowledge.\n"
        "- Preserve each input issuer name exactly.\n"
        "- Preserve each input issuer category exactly.\n"
        "- Return only valid JSON.\n"
        "- Do not use Markdown code fences.\n"
        "- Do not add fields outside the required schema.\n\n"
        "Required JSON schema\n\n"
        "{\n"
        '  "schema_version": "1.0",\n'
        '  "issuers": [\n'
        "    {\n"
        '      "issuer": "1822direkt",\n'
        '      "issuer_category": "Direktbank",\n'
        '      "possible_document_types": [\n'
        "        {\n"
        '          "document_type": "Kontoauszug",\n'
        '          "primary_recognition_term": "Kontoauszug"\n'
        "        },\n"
        "        {\n"
        '          "document_type": "TAN-Brief",\n'
        '          "primary_recognition_term": "Aktivierungs-PIN"\n'
        "        }\n"
        "      ]\n"
        "    }\n"
        "  ]\n"
        "}\n\n"
        "Input issuers\n\n"
        f"{issuer_input}"
    )