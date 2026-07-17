# Stage-1 Backend Orchestrator

## Architecture

The Orsi backend Stage-1 workflow is now a thin orchestrator over the permanent
pipeline entry points. Backend code does not duplicate inspection, inventory,
OCR/evidence, Gemini, enrichment, boundary, splitting, or report-generation
logic.

The backend layer is responsible for:

- choosing when to call the permanent pipelines;
- reporting safe stage status;
- supporting artifact-based resume;
- returning safe API responses.

## Pipeline Order

1. `FOLDER_TO_INSPECTION_PREVIEW`
2. `FOLDER_TO_INITIAL_INVENTORY`
3. `PDF_FOLDER_TO_PAGE_EVIDENCE`
4. `PAGE_EVIDENCE_TO_FOLDER_KNOWLEDGE`
5. `FOLDER_ISSUERS_TO_DOCUMENT_TAXONOMY`
6. `FOLDER_KNOWLEDGE_TO_ENRICHED_INVENTORY`
7. `FOLDER_ANALYSIS_TO_DOCUMENT_BOUNDARIES`
8. `DOCUMENT_BOUNDARIES_TO_SPLIT_DOCUMENTS`
9. `FORMAT_STAGE1_FOLDER_REPORT`

## Artifact-Based Resume

Resume status is determined only from current Stage-1 artifacts:

- Stage 1: `<target>/_orsi/folder_tree.txt`
- Stage 2: `<target>/_orsi/inventory.csv`
- Stage 3: `<target>/_orsi/folder_knowledge/pdf_page_evidence.txt`
- Stage 4: `<target>/_orsi/folder_knowledge/folder_analysis_result.json`
- Stage 5: `<target>/_orsi/folder_knowledge/issuer_document_taxonomy.json`
- Stage 6: `inventory.csv` has the canonical enrichment columns
- Stage 7: `<target>/_orsi/folder_knowledge/document_boundaries.json`
- Stage 8: split inventory when confirmed boundaries exist, otherwise
  `document_boundaries.json` is sufficient
- Stage 9: `<target>/_orsi/folder_report.txt`

The status service does not inspect obsolete inventory boundary strings and
does not use old page-count threshold logic.

## API Endpoints

`GET /`

Returns the browser UI.

`POST /api/choose-folder`

Opens the native macOS folder picker and returns only safe folder-path preview
metadata. Choosing a folder does not start Stage 1.

`POST /api/stage1/status`

Request:

```json
{
  "folder_path": "/path/to/folder"
}
```

Response:

Artifact-based `inspect_stage1_status(...)` output.

`POST /api/stage1/run`

Request:

```json
{
  "folder_path": "/path/to/folder",
  "resume_from_stage": null
}
```

`resume_from_stage` may be `null` or an integer from `1` through `9`.

Response:

Safe `run_stage1(...)` output.

## Safe Output Contract

Backend responses do not include:

- Gemini prompts;
- Gemini responses;
- PDF text;
- API keys;
- personal extracted values;
- tracebacks.

Returned stage data is limited to stage numbers, pipeline IDs, status values,
known artifact paths, AI job state paths, timing metadata, and safe error text.

## Synchronous Limitation

Stage 1 may take time because OCR and Gemini retry windows can be long. The
current backend endpoint remains synchronous to match the existing backend
architecture. Background execution, queues, cancellation, and progress polling
are later backend concerns.

## Relationship To Actions And Pipelines

Actions own implementation details.

Pipelines provide stable public entry points for each permanent processing
step.

The backend orchestrator calls those pipeline entry points in order and never
reimplements their internal behavior.
