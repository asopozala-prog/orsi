# PDF_FOLDER_TO_PAGE_EVIDENCE

Pipeline ID:
`PDF_FOLDER_TO_PAGE_EVIDENCE`

Purpose:
Create deterministic page-level text evidence for every PDF in a selected folder.

Input:
A target folder containing PDFs.

Output:
`_orsi/folder_knowledge/pdf_page_evidence.txt`

Data type:
UTF-8 plain text.

Technique:
The action recursively collects PDFs while ignoring `_orsi` and other underscore-prefixed internal folders. Each PDF is read page by page using embedded text with full-page OCR fallback. German grammatical stopwords are filtered, then folder-level repeated token/bigram summaries, file-level summaries, and per-page keyword, phrase, marker, source, and token-count evidence are written.

Component files:
`shared/pdf_page_text.py`
`shared/language/german_stopwords.py`
`actions/pdf_page_keyword_evidence.py`
`actions/initialize_folder_knowledge_storage.py`
`actions/build_folder_pdf_evidence_report.py`

Dependency flow:
`actions/build_folder_pdf_evidence_report.py` calls `actions/pdf_page_keyword_evidence.py`, `shared/pdf_page_text.py`, and `shared/language/german_stopwords.py`.

Side effects:
Creates `_orsi/` and `_orsi/folder_knowledge/` when missing. Creates missing `file_knowledge.json` and `layout_knowledge.json` placeholders. Writes `pdf_page_evidence.txt`. It does not modify PDFs or inventory files.

Failure behavior:
Fails if the target folder does not exist, is not a folder, contains no PDFs, or if PDF reading fails. Errors are surfaced as safe operational exceptions or CLI `safe error` messages.

Human involvement:
The human selects the target folder and decides when to run the action.

External AI usage:
None.

Current status:
Canonical.

Exact manual command:

```bash
python3 -m actions.build_folder_pdf_evidence_report "/path/to/target/folder"
```

Executable orchestrator:

Python module:
`pipelines.pdf_folder_to_page_evidence`

Public function:
`run_pdf_folder_to_page_evidence`

Exact manual command:

```bash
python3 -m pipelines.pdf_folder_to_page_evidence "/path/to/target/folder"
```
