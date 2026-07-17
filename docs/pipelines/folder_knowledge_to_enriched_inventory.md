# FOLDER_KNOWLEDGE_TO_ENRICHED_INVENTORY

Purpose:
Enrich the existing Stage-1 inventory with conservative issuer and document-type
values derived from validated folder knowledge and the issuer document taxonomy.

Input:
- `<target>/_orsi/inventory.csv`
- `<target>/_orsi/folder_knowledge/folder_analysis_result.json`
- `<target>/_orsi/folder_knowledge/issuer_document_taxonomy.json`
- optional Orsi Brain Document Library at `orsi_brain/knowledge/document_library/`

Output:
- updated `<target>/_orsi/inventory.csv`
- regenerated `<target>/_orsi/folder_report.txt`

Technique:
The pipeline delegates to `actions.enrich_stage1_inventory`. It reads the
existing canonical inventory header and updates existing rows only. It does not
create duplicate rows, rename columns, reorder columns, or introduce a second
inventory schema.

Matching behavior:
Issuer selection happens first using conservative alias matching against
filename, folder path, and keywords. Document-type matching is then scoped to
the matched issuer's `possible_document_types` and considers filename,
keywords, primary recognition terms, and related terms. A document type is
written only when exactly one strongest valid match remains within the issuer.

Populated fields:
- `issuer`
- `document_type`
- `canonical_document_type`
- `extraction_status`
- `last_inspected_at`

Unknown or ambiguous values are left unchanged or empty. Stage 1 does not fill
layout IDs, layout versions, document issue dates, relevant time, or document
numbers.

Components:
- `actions/enrich_stage1_inventory.py`
- `actions/format_folder_analysis_report.py`
- `actions/document_library.py`
- `pipelines/folder_knowledge_to_enriched_inventory.py`

Public function:
`run_folder_knowledge_to_enriched_inventory`

CLI:
```bash
python3 -m pipelines.folder_knowledge_to_enriched_inventory \
  "/path/to/target/folder"
```

External AI:
None. It consumes already persisted folder knowledge and taxonomy JSON.

Status:
Stable Stage-1 pipeline.
