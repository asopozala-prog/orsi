# Stage-1 Acceptance Orchestrator

## Purpose

`run_bk_stage1_acceptance.py` is a temporary workbench acceptance-test
orchestrator for the permanent Stage-1 pipelines. It does not replace the
backend orchestrator and does not duplicate pipeline implementation logic.

## Workflow

The script calls the permanent public pipeline functions in this order:

1. `FOLDER_TO_INSPECTION_PREVIEW`
2. `FOLDER_TO_INITIAL_INVENTORY`
3. `PDF_FOLDER_TO_PAGE_EVIDENCE`
4. `PAGE_EVIDENCE_TO_FOLDER_KNOWLEDGE`
5. `FOLDER_ISSUERS_TO_DOCUMENT_TAXONOMY`
6. `FOLDER_KNOWLEDGE_TO_ENRICHED_INVENTORY`
7. `FOLDER_ANALYSIS_TO_DOCUMENT_BOUNDARIES`
8. `DOCUMENT_BOUNDARIES_TO_SPLIT_DOCUMENTS`
9. `FORMAT_STAGE1_FOLDER_REPORT`

Stage 4 uses the existing folder-knowledge pipeline exactly as implemented,
including its AI retry runner.

Stage 5 uses a separate Gemini job to create a reusable issuer document
taxonomy from issuer names and categories only. This taxonomy is not yet wired
into inventory enrichment or matching.

Stages 7 and 8 connect Gemini's suspected multi-document ranges to automatic
splitting. Python validates exact source-file matches and complete page
coverage before confirming a boundary. Confirmed files are split into
`<target>/split_documents/`; uncertain files remain for human review. Original
PDFs are never modified.

## Resume Behavior

Use `--resume-from-stage` with values `1` through `9`.

When resuming, the script verifies every earlier stage's required output before
skipping it. If any required earlier artifact is missing, the script stops with
`safe error:` and does not continue.

## Expected Outputs

- Stage 1: `<target>/_orsi/folder_tree.txt`
- Stage 2: `<target>/_orsi/inventory.csv`
- Stage 3: `<target>/_orsi/folder_knowledge/pdf_page_evidence.txt`
- Stage 4: `<target>/_orsi/folder_knowledge/folder_analysis_result.json`
- Stage 5: `<target>/_orsi/folder_knowledge/issuer_document_taxonomy.json`
- Stage 6: `<target>/_orsi/inventory.csv`
- Stage 6: `<target>/_orsi/folder_report.txt`
- Stage 7: `<target>/_orsi/folder_knowledge/document_boundaries.json`
- Stage 8: `<target>/split_documents/inventory.csv` when confirmed splits exist
- Stage 9: `<target>/_orsi/folder_report.txt`
- AI job state: `<target>/_orsi/ai_jobs/folder_analysis.json`
- AI job state: `<target>/_orsi/ai_jobs/issuer_document_taxonomy.json`

## AI Retry Behavior

The orchestrator does not implement retry logic itself. The Stage-4 and Stage-5
permanent pipelines wrap only their Gemini requests in the shared AI retry
runner. Parsing, validation, report generation, and filesystem writes remain
outside the retry loop.

## Usage

```bash
python3 -m workbench.run_bk_stage1_acceptance
python3 -m workbench.run_bk_stage1_acceptance --resume-from-stage 3
python3 -m workbench.run_bk_stage1_acceptance --resume-from-stage 5
python3 -m workbench.run_bk_stage1_acceptance --target-folder /path/to/folder
```
