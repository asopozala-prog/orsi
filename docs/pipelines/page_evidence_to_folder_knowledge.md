# PAGE_EVIDENCE_TO_FOLDER_KNOWLEDGE

Pipeline ID:
`PAGE_EVIDENCE_TO_FOLDER_KNOWLEDGE`

Purpose:
Analyze saved PDF page evidence into human-facing folder knowledge and machine-readable Stage-1 folder analysis.

Input:
`_orsi/folder_knowledge/pdf_page_evidence.txt`

Outputs:
`_orsi/folder_report.txt`
`_orsi/folder_knowledge/folder_analysis_result.json`

Data type:
UTF-8 text input, UTF-8 human report output, and UTF-8 JSON output.

Technique:
The action reads the saved evidence, builds the Stage-1 folder-document analysis prompt, and sends it through the local model gate using the `stage1_folder_analysis` task group. Gemini returns folder knowledge, issuer taxonomy, and suspected page partitions. Python validates response markers, JSON shape, evidence filenames, duplicate suspected entries, positive page ranges, complete contiguous page partitions, and issuer taxonomy structure before any output is written.

Issuer taxonomy schema:
Each issuer contains `issuer`, `issuer_category`, and `possible_document_types`.
Each possible document type contains `document_type`,
`primary_recognition_term`, and `related_terms`.

Stage-1 multi-document logic:
Stage 1 is not layout learning. It uses only early folder evidence: a different
issuer later in the same PDF, or a later first-page candidate supported by a
known document type or primary recognition term. It does not use layout IDs,
layout versions, executable extraction rules, document issue dates, or document
numbers.

Component files:
`shared/ai/prompts/folder_document_analysis_prompt.py`
`shared/ai/model_gate.py`
`actions/initialize_folder_knowledge_storage.py`
`actions/run_folder_document_analysis.py`

Dependency flow:
`actions/run_folder_document_analysis.py` calls `shared/ai/prompts/folder_document_analysis_prompt.py` and `shared/ai/model_gate.py`.

Side effects:
Creates `_orsi/` and `_orsi/folder_knowledge/` when missing. Creates missing `file_knowledge.json` and `layout_knowledge.json` placeholders. Writes `_orsi/folder_report.txt` and `_orsi/folder_knowledge/folder_analysis_result.json` only after the Gemini response validates. The human report is formatted from validated JSON and includes folder summary, issuer taxonomy, suspected or unresolved multi-document files, optional automatic split results, and optional inventory summary. It does not update inventory and does not modify PDFs.

Failure behavior:
Fails if the target folder or evidence file is missing, evidence is empty or malformed, the provider request fails, Gemini returns invalid sections or JSON, suspected filenames are unknown or duplicated, or suspected page ranges do not form complete page partitions.

Human involvement:
The human decides when to run the external analysis and must treat the result as hypothesis/analysis until reviewed.

External AI usage:
Yes.

Current status:
Canonical.

Exact manual command:

```bash
python3 -m actions.run_folder_document_analysis "/path/to/target/folder"
```

Executable orchestrator:

Python module:
`pipelines.page_evidence_to_folder_knowledge`

Public function:
`run_page_evidence_to_folder_knowledge`

Exact manual command:

```bash
python3 -m pipelines.page_evidence_to_folder_knowledge "/path/to/target/folder"
```
