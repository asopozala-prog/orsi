# Pipeline Registry

## FOLDER_TO_INSPECTION_PREVIEW

[Detailed document](folder_to_inspection_preview.md)

Input:
Unknown local folder

Outputs:
`_orsi/folder_tree.txt`
preview metadata
estimated inspection runtime
PDF workload summary

Technique:
Recursive filesystem traversal.
File-type counting.
Lightweight PDF page counting.
Rule-based runtime estimation.

Primary components:
`actions/inspect_folder_preview.py`
`actions/folder_tree_builder.py`
`orsi/backend/inspection_service.py`

External AI:
None

Status:
Canonical

## FOLDER_TO_INITIAL_INVENTORY

[Detailed document](folder_to_initial_inventory.md)

Input:
User-approved target folder after preview

Output:
`_orsi/inventory.csv`

Existing artifact reused:
`_orsi/folder_tree.txt`

Technique:
Recursive file inventory.
Stable local file identifiers.
Lightweight PDF metadata inspection.

Primary components:
`actions/build_initial_folder_inventory.py`
`actions/build_inventory.py`
`actions/inspect_folder_preview.py`
`orsi/backend/inspection_service.py`

External AI:
None

Status:
Canonical

## PDF_FOLDER_TO_PAGE_EVIDENCE

[Detailed document](pdf_folder_to_page_evidence.md)

Input:
Folder containing PDFs

Output:
`_orsi/folder_knowledge/pdf_page_evidence.txt`

Technique:
Embedded PDF text with full-page OCR fallback.
German stopword filtering.
Per-page keyword, bigram, and pagination-marker extraction.

Primary components:
`shared/pdf_page_text.py`
`shared/language/german_stopwords.py`
`actions/pdf_page_keyword_evidence.py`
`actions/build_folder_pdf_evidence_report.py`

External AI:
None

Status:
Canonical

## PAGE_EVIDENCE_TO_FOLDER_KNOWLEDGE

[Detailed document](page_evidence_to_folder_knowledge.md)

Input:
`_orsi/folder_knowledge/pdf_page_evidence.txt`

Outputs:
`_orsi/folder_report.txt`
`_orsi/folder_knowledge/folder_analysis_result.json`

Technique:
LLM analysis through the model gate.

Primary components:
`shared/ai/prompts/folder_document_analysis_prompt.py`
`shared/ai/model_gate.py`
`actions/run_folder_document_analysis.py`

External AI:
Yes

Status:
Canonical
