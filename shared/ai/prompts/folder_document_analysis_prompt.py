"""Build the folder-level Gemini analysis prompt from extracted PDF evidence."""

from __future__ import annotations


def build_folder_document_analysis_prompt(
    evidence_text: str,
) -> str:
    """Build the permanent folder-document analysis prompt."""
    return (
        "The input data is extracted from an unknown local document folder.\n\n"

        "Your task is to create folder knowledge for later deterministic "
        "Python processing.\n\n"

        "Return two sections:\n\n"

        "HUMAN_REPORT\n\n"
        "A concise human-readable folder report.\n\n"

        "JSON_RESULT\n\n"
        "One valid JSON object using exactly the required structure below.\n\n"

        "TASK 1 — FOLDER REPORT\n\n"

        "Write exactly three concise sentences describing:\n"
        "- what the folder is mainly about;\n"
        "- the principal issuers or organization types;\n"
        "- the main document families and relevant time span when visible.\n\n"
        "The three folder_report sentences must be written in clear English.\n"
        "Preserve official German organization names and German document names.\n\n"

        "TASK 2 — ISSUER KNOWLEDGE\n\n"

        "Identify every issuer supported by the folder evidence.\n\n"

        "For every issuer provide:\n"
        "- the issuer name;\n"
        "- the organization category;\n"
        "- a taxonomy of possible German document types genuinely associated "
        "with that issuer.\n\n"

        "For possible document types, search in this order:\n"
        "1. issuer-specific knowledge;\n"
        "2. organization-type knowledge;\n"
        "3. general German administrative or commercial practice.\n\n"

        "Only proceed to the next level when the previous level is "
        "insufficient.\n\n"

        "Do not invent document types.\n"
        "Do not create merely plausible examples.\n"
        "Include only document types commonly known for the issuer or, when "
        "issuer-specific knowledge is limited, for that type of German "
        "organization.\n\n"

        "For every possible document type provide:\n"
        "- document_type: the canonical German document name;\n"
        "- primary_recognition_term: exactly one strongest German title, "
        "field label, legal term, standardized identifier, or phrase that "
        "most reliably distinguishes this document type;\n"
        "- related_terms: number types, identifiers, field labels, or "
        "categories that may support later recognition.\n\n"

        "The primary_recognition_term must contain only one term.\n"
        "Prefer an official document title when it uniquely identifies the "
        "document.\n"
        "When no unique title exists, use the strongest identifying field "
        "label or legal term.\n\n"

        "The possible document taxonomy is background issuer knowledge.\n"
        "It does not prove that every listed document type exists in the "
        "current folder.\n\n"

        "TASK 3 — SUSPECTED MULTI-DOCUMENT FILES\n\n"

        "Analyze every file and identify files that may contain more than one "
        "logical document.\n\n"

        "Use two principal signals:\n"
        "1. a different issuer appears later in the same PDF;\n"
        "2. a new first-page-style document beginning appears later in the "
        "same PDF, including a strong document title or primary recognition "
        "term.\n\n"

        "For every suspected file:\n"
        "- list every suspected logical document unit;\n"
        "- give the start and end page of each unit;\n"
        "- identify the suspected document type;\n"
        "- give a short reason for each suspected boundary.\n\n"

        "Do not claim certainty when the evidence is incomplete.\n"
        "Do not skip any file during the multi-document review.\n\n"

        "JSON_RESULT must use exactly this structure:\n\n"

        "{\n"
        '  "folder_report": [\n'
        '    "Sentence 1.",\n'
        '    "Sentence 2.",\n'
        '    "Sentence 3."\n'
        "  ],\n"

        '  "issuers": [\n'
        "    {\n"
        '      "issuer": "1822direkt",\n'
        '      "issuer_category": "Direktbank",\n'
        '      "possible_document_types": [\n'
        "        {\n"
        '          "document_type": "Kontoauszug",\n'
        '          "primary_recognition_term": "Kontoauszug",\n'
        '          "related_terms": [\n'
        '            "Auszug-Nr.",\n'
        '            "IBAN",\n'
        '            "Anfangssaldo",\n'
        '            "Endsaldo"\n'
        "          ]\n"
        "        },\n"
        "        {\n"
        '          "document_type": "TAN-Brief",\n'
        '          "primary_recognition_term": "Aktivierungs-PIN",\n'
        '          "related_terms": [\n'
        '            "Online-Banking",\n'
        '            "Freischaltung"\n'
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
        '          "end_page": 4,\n'
        '          "suspected_document_type": "Kontoauszug",\n'
        '          "boundary_reason": "Pages 1-4 form the account statement."\n'
        "        },\n"
        "        {\n"
        '          "document_number": 2,\n'
        '          "start_page": 5,\n'
        '          "end_page": 5,\n'
        '          "suspected_document_type": "Gebührenmitteilung",\n'
        '          "boundary_reason": "Page 5 begins with a new document title '
        'and first-page-style structure."\n'
        "        }\n"
        "      ]\n"
        "    }\n"
        "  ]\n"
        "}\n\n"

        "OUTPUT RULES\n\n"

        "- Use German document names.\n"
        "- Use German recognition terms.\n"
        "- Do not include explanations outside HUMAN_REPORT and JSON_RESULT.\n"
        "- Do not add fields outside the required JSON structure.\n"
        "- Do not include personal extracted values in issuer taxonomy.\n"
        "- Do not treat possible document types as observed folder facts.\n"
        "- Do not invent document numbers, dates, or page boundaries.\n"
        "- Return valid JSON without Markdown code fences.\n\n"

        "INPUT DATA\n\n"
        f"{evidence_text}"
    )
