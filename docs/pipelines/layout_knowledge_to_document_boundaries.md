# LAYOUT_KNOWLEDGE_TO_DOCUMENT_BOUNDARIES

Input:
Managed folder with `_orsi/folder_identity.json`, `_orsi/inventory.csv`,
`_orsi/folder_knowledge/folder_analysis_result.json`, and reviewed or candidate
issuer layout knowledge.

Output:
`_orsi/folder_knowledge/document_boundaries.json`

Technique:
Read-only PDF page text extraction.
Conservative layout-anchor matching.
No LLM call.

Boundary acceptance:
Confirmed multi-document output is written only when the selected layout is
identified, page ranges cover the full PDF without gaps or overlaps, every
logical unit starts with issuer-anchor evidence plus layout-specific
first-page evidence, and confidence meets the local threshold.

External AI:
None

Status:
Experimental
