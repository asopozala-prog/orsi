"""Prompt builder for folder-level document analysis from PDF evidence."""

from __future__ import annotations


def build_folder_document_analysis_prompt(
    evidence_text: str,
) -> str:
    """Build Mei's proven folder-document analysis prompt."""
    return (
        "The input data is extracted from an unknown file folder.\n\n"
        "Give me:\n\n"
        "1. A short report about what this folder is about, in 3 sentences.\n\n"
        "2. A list of issuers based on the given data.\n\n"
        "For each issuer:\n"
        "2a. Give a breakdown of the specific German document types "
        "associated with this issuer.\n"
        "2b. Give the related number types or categories for each document "
        "type.\n\n"
        "You may use your general knowledge of German reality and typical "
        "German documents when the input data is not fully clear.\n\n"
        "3. Analyze every file and list all files you suspect contain "
        "multiple documents.\n\n"
        "For every suspected file:\n"
        "- list every suspected document unit;\n"
        "- give the page number or page range for each document unit;\n"
        "- give a short reason for the suspected boundary;\n"
        "- do not skip any file when checking for multiple documents.\n\n"
        "Return two sections:\n\n"
        "HUMAN_REPORT\n\n"
        "A concise human-readable report.\n\n"
        "JSON_RESULT\n\n"
        "A valid JSON object using exactly this structure:\n\n"
        "{\n"
        '  "folder_report": [\n'
        '    "Sentence 1.",\n'
        '    "Sentence 2.",\n'
        '    "Sentence 3."\n'
        "  ],\n"
        '  "issuers": [\n'
        "    {\n"
        '      "issuer": "BKK firmus",\n'
        '      "issuer_category": "Krankenkasse",\n'
        '      "possible_document_types": [\n'
        "        {\n"
        '          "document_type": "Beitragsbescheid",\n'
        '          "related_terms": [\n'
        '            "Versichertennummer",\n'
        '            "Beitragsnummer",\n'
        '            "Mitgliedsnummer"\n'
        "          ]\n"
        "        }\n"
        "      ]\n"
        "    }\n"
        "  ],\n"
        '  "suspected_multi_document_files": [\n'
        "    {\n"
        '      "filename": "example.pdf",\n'
        '      "reason": "Short explanation.",\n'
        '      "suspected_documents": [\n'
        "        {\n"
        '          "document_number": 1,\n'
        '          "start_page": 1,\n'
        '          "end_page": 2,\n'
        '          "suspected_document_type": "Beitragsbescheid",\n'
        '          "boundary_reason": "Page 3 appears to restart with a '
        'new issuer/header."\n'
        "        }\n"
        "      ]\n"
        "    }\n"
        "  ]\n"
        "}\n\n"
        "Do not add fields outside this JSON structure.\n\n"
        "Input data:\n"
        f"{evidence_text}"
    )
