"""Prompt builder for disposable issuer-layout learning experiments."""

from __future__ import annotations


def build_issuer_layout_analysis_prompt(
    *,
    issuer: str,
    specimen_filename: str,
) -> str:
    """Build the v1.1 executable issuer-layout analysis prompt."""
    return (
        "The attached PDF is a representative example from the named issuer.\n\n"
        f"Issuer: {issuer}\n"
        f"Specimen filename: {specimen_filename}\n\n"
        "Analyze the visual and textual layout as reusable executable guidance "
        "for Python. Do not extract personal values from this specimen. Instead, "
        "produce rules that tell Python exactly what field to locate and how.\n\n"
        "The current page reader returns page text only, not coordinates. "
        "expected_region may be preserved as advisory human metadata, but runtime "
        "rules must use page roles, line position, labels, anchor windows, regex, "
        "exclusions, and deterministic candidate ranking.\n\n"
        "Return exactly two sections:\n\n"
        "HUMAN_REPORT\n\n"
        "A concise human-readable explanation of the issuer layout and cautions.\n\n"
        "JSON_RESULT\n\n"
        "A valid JSON object matching this executable v1.1 layout schema:\n\n"
        "{\n"
        '  "schema_version": "1.1",\n'
        '  "issuer_layouts": [\n'
        "    {\n"
        '      "layout_id": "BK-COMMERZBANK-V1",\n'
        f'      "issuer": "{issuer}",\n'
        '      "language": "de",\n'
        '      "review_status": "candidate",\n'
        '      "issuer_anchors": [\n'
        "        {\n"
        f'          "text": "{issuer}",\n'
        '          "match_mode": "contains",\n'
        '          "page_roles": ["first_page", "continuation_page"],\n'
        '          "required": true,\n'
        '          "weight": 3\n'
        "        }\n"
        "      ],\n"
        '      "page_role_rules": {\n'
        '        "first_page": {\n'
        '          "all_of": [],\n'
        '          "any_of": ["Kontoauszug vom", "Auszug-Nr."],\n'
        '          "none_of": [],\n'
        '          "minimum_score": 2\n'
        "        },\n"
        '        "continuation_page": {\n'
        '          "all_of": [],\n'
        '          "any_of": ["Seite-Nr.", "IBAN"],\n'
        '          "none_of": [],\n'
        '          "minimum_score": 1\n'
        "        }\n"
        "      },\n"
        '      "document_type_signatures": [\n'
        "        {\n"
        '          "document_type": "Kontoauszug",\n'
        '          "canonical_document_type_hint": "Bankauszug",\n'
        '          "page_roles": ["first_page"],\n'
        '          "all_of": [],\n'
        '          "any_of": ["Kontoauszug vom", "Auszug-Nr."],\n'
        '          "none_of": ["Preis- und Leistungsverzeichnis"],\n'
        '          "minimum_score": 1\n'
        "        }\n"
        "      ],\n"
        '      "document_number_policy": {\n'
        '        "status": "extract",\n'
        '        "notes": ""\n'
        "      },\n"
        '      "field_extraction_rules": [\n'
        "        {\n"
        '          "field_name": "document_issue_date",\n'
        '          "field_role": "document_issue_date",\n'
        '          "value_type": "date",\n'
        '          "page_roles": ["first_page"],\n'
        '          "anchor_labels": ["Kontoauszug vom"],\n'
        '          "anchor_match_mode": "contains",\n'
        '          "value_regex_patterns": ["(?P<value>\\\\d{2}\\\\.\\\\d{2}\\\\.\\\\d{4})"],\n'
        '          "search_scope": {\n'
        '            "same_line": true,\n'
        '            "following_lines": 1,\n'
        '            "preceding_lines": 0\n'
        "          },\n"
        '          "nearby_required": [],\n'
        '          "nearby_optional": ["Auszug-Nr."],\n'
        '          "exclude_labels": ["Alter Kontostand vom", "Neuer Kontostand vom", "Valuta", "Buchungsdatum"],\n'
        '          "exclude_context": ["transaction table", "account balance"],\n'
        '          "candidate_ranking": ["anchor_same_line", "anchor_nearest", "first_page", "earliest_text_position"],\n'
        '          "normalization": {\n'
        '            "type": "date",\n'
        '            "accepted_input_formats": ["DD.MM.YYYY"],\n'
        '            "output_format": "YYYY-MM-DD"\n'
        "          },\n"
        '          "required": true,\n'
        '          "confidence_weight": 3\n'
        "        },\n"
        "        {\n"
        '          "field_name": "document_number",\n'
        '          "field_role": "document_number",\n'
        '          "value_type": "identifier",\n'
        '          "page_roles": ["first_page"],\n'
        '          "anchor_labels": ["Auszug-Nr."],\n'
        '          "anchor_match_mode": "contains",\n'
        '          "value_regex_patterns": ["(?P<value>[0-9]{1,4})"],\n'
        '          "search_scope": {\n'
        '            "same_line": true,\n'
        '            "following_lines": 1,\n'
        '            "preceding_lines": 0\n'
        "          },\n"
        '          "nearby_required": [],\n'
        '          "nearby_optional": ["Seite-Nr."],\n'
        '          "exclude_labels": ["Seite-Nr.", "IBAN", "BIC"],\n'
        '          "exclude_context": ["page number", "bank account identifier"],\n'
        '          "candidate_ranking": ["anchor_same_line", "anchor_nearest", "first_page"],\n'
        '          "normalization": {\n'
        '            "type": "identifier",\n'
        '            "strip_whitespace": true,\n'
        '            "uppercase": false\n'
        "          },\n"
        '          "required": true,\n'
        '          "confidence_weight": 3\n'
        "        }\n"
        "      ],\n"
        '      "relevant_time_rule": {\n'
        '        "preferred_field_role": "reporting_month",\n'
        '        "fallback_field_roles": ["document_issue_date"],\n'
        '        "output_precision": "month",\n'
        '        "filename_format": "YYYY-MM"\n'
        "      },\n"
        '      "specimens": [\n'
        "        {\n"
        f'          "filename": "{specimen_filename}",\n'
        '          "page_count": 1\n'
        "        }\n"
        "      ],\n"
        '      "layout_variations": []\n'
        "    }\n"
        "  ]\n"
        "}\n\n"
        "Required schema principles:\n"
        "- field_name is the inventory/output field;\n"
        "- field_role describes semantic meaning;\n"
        "- anchor_labels identify where extraction begins;\n"
        "- every regex must use a named group called value;\n"
        "- exactly one document_issue_date rule is required;\n"
        "- document_number is optional: use document_number_policy.status "
        '"extract" with exactly one document_number rule when present, or '
        '"not_present" with zero document_number rules when absent;\n'
        '- when absent, use "document_number_policy": {"status": '
        '"not_present", "notes": "<short explanation>"};\n'
        "- do not invent a month/year surrogate as document_number;\n"
        "- expected_region is advisory only;\n"
        "- do not include extracted personal values in layout knowledge;\n"
        "- do not add inventory-writing, renaming, moving, or file-modifying "
        "instructions."
    )
