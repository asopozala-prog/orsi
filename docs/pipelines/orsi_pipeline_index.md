# Orsi Pipeline Index

**Purpose**

This document is the master index of every permanent Orsi pipeline.

Each pipeline has:

- a permanent Pipeline Number (Pxx)
- a unique Pipeline ID
- one Python entry module
- one documentation file
- one development stage

The pipeline number never changes.

---

# Pipeline Statistics

| Category | Count |
|----------|------:|
| Permanent Pipelines | 12 |
| Experimental Pipelines | 0 |
| Archived Workbench Pipelines | 5 |

Last Updated:
2026-07-16

---

# Stage 1 — Folder Understanding

Purpose:

Understand a folder before Orsi takes management responsibility.

| No. | Pipeline ID | Python Module | Documentation | Status |
|------|-------------|---------------|---------------|--------|
| P01 | FOLDER_TO_INSPECTION_PREVIEW | pipelines/folder_to_inspection_preview.py | docs/pipelines/folder_to_inspection_preview.md | Stable |
| P02 | FOLDER_TO_INITIAL_INVENTORY | pipelines/folder_to_initial_inventory.py | docs/pipelines/folder_to_initial_inventory.md | Stable |
| P03 | PDF_FOLDER_TO_PAGE_EVIDENCE | pipelines/pdf_folder_to_page_evidence.py | docs/pipelines/pdf_folder_to_page_evidence.md | Stable |
| P04 | PAGE_EVIDENCE_TO_FOLDER_KNOWLEDGE | pipelines/page_evidence_to_folder_knowledge.py | docs/pipelines/page_evidence_to_folder_knowledge.md | Stable |

---

# Human Decision

Human decides whether Orsi should manage this folder.

Decision source:

```
_orsi/folder_report.txt
```

If approved:

```
folder_registration_request.json
```

---

# Stage 1.5 — Folder Registration

Purpose:

Register the folder inside Orsi Brain and establish its permanent identity.

| No. | Pipeline ID | Python Module | Documentation | Status |
|------|-------------|---------------|---------------|--------|
| P05 | FOLDER_REGISTRATION_REQUEST_TO_MANAGED_FOLDER | pipelines/folder_registration_request_to_managed_folder.py | docs/pipelines/folder_registration_request_to_managed_folder.md | Stable |

Outputs:

- folder_identity.json
- managed_folders.csv update

---

# Stage 2 — Issuer Layout Learning

Purpose:

Learn executable document layouts from representative PDFs.

| No. | Pipeline ID | Python Module | Documentation | Status |
|------|-------------|---------------|---------------|--------|
| P06 | FOLDER_KNOWLEDGE_TO_ISSUER_SPECIMEN_CANDIDATES | pipelines/folder_knowledge_to_issuer_specimen_candidates.py | docs/pipelines/folder_knowledge_to_issuer_specimen_candidates.md | Stable |
| P07 | APPROVED_ISSUER_SPECIMENS_TO_LAYOUT_KNOWLEDGE | pipelines/approved_issuer_specimens_to_layout_knowledge.py | docs/pipelines/approved_issuer_specimens_to_layout_knowledge.md | Stable |
| P08 | ISSUER_LAYOUT_CANDIDATES_TO_LAYOUT_KNOWLEDGE | pipelines/issuer_layout_candidates_to_layout_knowledge.py | docs/pipelines/issuer_layout_candidates_to_layout_knowledge.md | Stable |

Outputs:

```
layout_knowledge.json
```

---

# Stage 3 — Document Processing

Purpose:

Apply learned layout knowledge to produce logical documents.

| No. | Pipeline ID | Python Module | Documentation | Status |
|------|-------------|---------------|---------------|--------|
| P09 | LAYOUT_KNOWLEDGE_TO_DOCUMENT_BOUNDARIES | pipelines/layout_knowledge_to_document_boundaries.py | docs/pipelines/layout_knowledge_to_document_boundaries.md | Experimental |
| P10 | DOCUMENT_BOUNDARIES_TO_SPLIT_DOCUMENTS | pipelines/document_boundaries_to_split_documents.py | docs/pipelines/document_boundaries_to_split_documents.md | Planned |

Outputs:

- document_boundaries.json
- split PDFs

---

# Stage 4 — Inventory

Purpose:

Produce the permanent logical document inventory.

| No. | Pipeline ID | Python Module | Documentation | Status |
|------|-------------|---------------|---------------|--------|
| P11 | MANAGED_FOLDER_TO_FINAL_INVENTORY | pipelines/managed_folder_to_final_inventory.py | docs/pipelines/managed_folder_to_final_inventory.md | Experimental |

Outputs:

```
final_inventory.csv
```

---

# Stage 5 — Renaming

Purpose:

Generate safe filenames and optionally rename documents.

| No. | Pipeline ID | Python Module | Documentation | Status |
|------|-------------|---------------|---------------|--------|
| P12 | FINAL_INVENTORY_TO_DOCUMENT_RENAMES | pipelines/final_inventory_to_document_renames.py | docs/pipelines/final_inventory_to_document_renames.md | Experimental |

Outputs:

- rename_plan.csv
- rename_audit.json

---

# Current Permanent Workflow

```
Folder

│

├── P01  Folder Preview

├── P02  Initial Inventory

├── P03  Page Evidence

├── P04  Folder Knowledge

│

▼

Human Decision

│

▼

P05  Folder Registration

│

▼

P06  Issuer Specimen Candidates

│

▼

Human Approval

│

▼

P07  Gemini Layout Learning

│

▼

P08  Permanent Layout Knowledge

│

▼

P09  Document Boundaries

│

▼

P10  Split Documents

│

▼

P11  Final Inventory

│

▼

P12  Rename Plan / Apply Rename
```

---

# Permanent Knowledge Produced

Orsi Brain

```
Managed Folder Registry
German Document Library
Folder Knowledge
Issuer Layout Knowledge
```

Managed Folder

```
folder_identity.json
folder_analysis_result.json
layout_knowledge.json
final_inventory.csv
rename_plan.csv
```

---

# Design Principles

- One pipeline = one responsibility.
- Ground Truth before assumptions.
- Human approval before permanent knowledge.
- Gemini proposes; Python validates and governs.
- Permanent knowledge is reusable.
- Pipeline numbers never change.