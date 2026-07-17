# Orsi Pipeline Index

**Purpose**

This document is the current index of active Orsi pipeline modules. Python files
under `pipelines/` are the ground truth.

Each active pipeline row lists:

- a documentation anchor number;
- the pipeline ID used by the module when available;
- the Python module;
- the matching documentation file;
- the primary action or responsibility.

Documentation anchor numbers are stable labels for orientation. Suffixed labels
preserve older anchors while allowing newer Stage-1 pipelines to be inserted
without renumbering established entries.

---

# Pipeline Statistics

| Category | Count |
|----------|------:|
| Active Pipeline Modules | 16 |
| Pipeline Documentation Files | 16 |
| Missing Pipeline Docs | 0 |
| Obsolete Pipeline Docs Found | 0 |
| Archived Pipeline Modules This Audit | 0 |

Last Updated:
2026-07-17

---

# Stage 1 — Folder Understanding

These pipelines run before managed-folder registration and are composed by the
Stage-1 backend orchestrator.

| No. | Pipeline ID | Python Module | Documentation | Status |
|------|-------------|---------------|---------------|--------|
| P01 | FOLDER_TO_INSPECTION_PREVIEW | `pipelines/folder_to_inspection_preview.py` | `docs/pipelines/folder_to_inspection_preview.md` | Stable |
| P02 | FOLDER_TO_INITIAL_INVENTORY | `pipelines/folder_to_initial_inventory.py` | `docs/pipelines/folder_to_initial_inventory.md` | Stable |
| P03 | PDF_FOLDER_TO_PAGE_EVIDENCE | `pipelines/pdf_folder_to_page_evidence.py` | `docs/pipelines/pdf_folder_to_page_evidence.md` | Stable |
| P04 | PAGE_EVIDENCE_TO_FOLDER_KNOWLEDGE | `pipelines/page_evidence_to_folder_knowledge.py` | `docs/pipelines/page_evidence_to_folder_knowledge.md` | Stable |
| P04A | FOLDER_ISSUERS_TO_DOCUMENT_TAXONOMY | `pipelines/folder_issuers_to_document_taxonomy.py` | `docs/pipelines/folder_issuers_to_document_taxonomy.md` | Experimental |
| P04B | FOLDER_KNOWLEDGE_TO_ENRICHED_INVENTORY | `pipelines/folder_knowledge_to_enriched_inventory.py` | `docs/pipelines/folder_knowledge_to_enriched_inventory.md` | Stable |
| P04C | FOLDER_ANALYSIS_TO_DOCUMENT_BOUNDARIES | `pipelines/folder_analysis_to_document_boundaries.py` | `docs/pipelines/folder_analysis_to_document_boundaries.md` | Experimental |
| P04D | DOCUMENT_BOUNDARIES_TO_SPLIT_DOCUMENTS | `pipelines/document_boundaries_to_split_documents.py` | `docs/pipelines/document_boundaries_to_split_documents.md` | Experimental |

Stage-1 backend order:

1. `FOLDER_TO_INSPECTION_PREVIEW`
2. `FOLDER_TO_INITIAL_INVENTORY`
3. `PDF_FOLDER_TO_PAGE_EVIDENCE`
4. `PAGE_EVIDENCE_TO_FOLDER_KNOWLEDGE`
5. `FOLDER_ISSUERS_TO_DOCUMENT_TAXONOMY`
6. `FOLDER_KNOWLEDGE_TO_ENRICHED_INVENTORY`
7. `FOLDER_ANALYSIS_TO_DOCUMENT_BOUNDARIES`
8. `DOCUMENT_BOUNDARIES_TO_SPLIT_DOCUMENTS`
9. `FORMAT_STAGE1_FOLDER_REPORT` through `actions/format_folder_analysis_report.py`

---

# Stage 1.5 — Folder Registration

These pipelines establish managed-folder identity after human approval.

| No. | Pipeline ID | Python Module | Documentation | Status |
|------|-------------|---------------|---------------|--------|
| P05 | FOLDER_REGISTRATION_REQUEST_TO_MANAGED_FOLDER | `pipelines/folder_registration_request_to_managed_folder.py` | `docs/pipelines/folder_registration_request_to_managed_folder.md` | Stable |
| P05A | FOLDER_TO_MANAGED_FOLDER_REGISTRATION | `pipelines/folder_to_managed_folder_registration.py` | `docs/pipelines/folder_to_managed_folder_registration.md` | Experimental direct-registration path |

---

# Stage 2 — Issuer Layout Learning

These pipelines select representative files, ask the model for layout
knowledge, and merge validated candidates into managed-folder layout knowledge.

| No. | Pipeline ID | Python Module | Documentation | Status |
|------|-------------|---------------|---------------|--------|
| P06 | FOLDER_KNOWLEDGE_TO_ISSUER_SPECIMEN_CANDIDATES | `pipelines/folder_knowledge_to_issuer_specimen_candidates.py` | `docs/pipelines/folder_knowledge_to_issuer_specimen_candidates.md` | Stable |
| P07 | APPROVED_ISSUER_SPECIMENS_TO_LAYOUT_KNOWLEDGE | `pipelines/approved_issuer_specimens_to_layout_knowledge.py` | `docs/pipelines/approved_issuer_specimens_to_layout_knowledge.md` | Experimental |
| P08 | ISSUER_LAYOUT_CANDIDATES_TO_LAYOUT_KNOWLEDGE | `pipelines/issuer_layout_candidates_to_layout_knowledge.py` | `docs/pipelines/issuer_layout_candidates_to_layout_knowledge.md` | Stable |

---

# Stage 3 — Managed-Folder Document Processing

These pipelines operate after managed-folder identity and, where applicable,
layout knowledge exist.

| No. | Pipeline ID | Python Module | Documentation | Status |
|------|-------------|---------------|---------------|--------|
| P09 | LAYOUT_KNOWLEDGE_TO_DOCUMENT_BOUNDARIES | `pipelines/layout_knowledge_to_document_boundaries.py` | `docs/pipelines/layout_knowledge_to_document_boundaries.md` | Experimental; module lacks `PIPELINE_ID` constant |
| P10 | MANAGED_FOLDER_TO_FINAL_INVENTORY | `pipelines/managed_folder_to_final_inventory.py` | `docs/pipelines/managed_folder_to_final_inventory.md` | Experimental; module lacks `PIPELINE_ID` constant |
| P11 | FINAL_INVENTORY_TO_DOCUMENT_RENAMES | `pipelines/final_inventory_to_document_renames.py` | `docs/pipelines/final_inventory_to_document_renames.md` | Experimental; module lacks `PIPELINE_ID` constant |

---

# Current Frontend/Backend Stage-1 Flow

The permanent Orsi frontend calls the backend Stage-1 orchestrator. The backend
uses only permanent pipeline entry points and the report-format action.

```text
Folder
  -> P01 Folder Preview
  -> P02 Initial Inventory
  -> P03 PDF Page Evidence
  -> P04 Folder Knowledge
  -> P04A Issuer Document Taxonomy
  -> P04B Enriched Inventory
  -> P04C Document Boundaries
  -> P04D Split Documents
  -> FORMAT_STAGE1_FOLDER_REPORT
```

The Stage-1 splitter writes confirmed automatic splits to:

```text
<target>/split_documents/
```

Original PDFs remain untouched.

---

# Documentation Audit Result

All active pipeline modules have matching documentation files.

No obsolete pipeline documentation files were found in `docs/pipelines/`.

No pipeline implementation files were archived during this documentation audit.
