# Orsi Actions Index

**Purpose**

This document is the current index of reusable modules under `actions/`. Python
files are the ground truth. Actions are implementation units used by pipelines,
backend orchestration, workbench tools, and future automation.

Actions should keep one clear responsibility and should not orchestrate whole
multi-step workflows. Pipelines compose actions.

---

# Action Statistics

| Category | Count |
|----------|------:|
| Active Action Modules | 38 |
| Indexed Action Modules | 38 |
| Verified Obsolete Actions Archived This Audit | 0 |

Last Updated:
2026-07-17

---

# Stage 1 — Folder Understanding

| Action | Python Module | Purpose | Primary Use |
|--------|---------------|---------|-------------|
| Inspect Folder Preview | `actions/inspect_folder_preview.py` | Validate a local folder, build `_orsi/folder_tree.txt`, and return safe preview/workload metadata. | `FOLDER_TO_INSPECTION_PREVIEW` |
| Folder Tree Builder | `actions/folder_tree_builder.py` | Build a plain-text recursive folder tree. | Preview and optional inventory refresh |
| Build Initial Folder Inventory | `actions/build_initial_folder_inventory.py` | Build `_orsi/inventory.csv` after preview approval. | `FOLDER_TO_INITIAL_INVENTORY` |
| Build Inventory | `actions/build_inventory.py` | Create the canonical filesystem inventory rows and header. | Initial inventory and legacy splitter support |
| Initialize Folder Knowledge Storage | `actions/initialize_folder_knowledge_storage.py` | Create `_orsi/folder_knowledge/` and missing knowledge placeholders without overwriting existing files. | Stage-1 evidence and AI actions |
| Build Folder PDF Evidence Report | `actions/build_folder_pdf_evidence_report.py` | Build full-folder PDF page evidence text. | `PDF_FOLDER_TO_PAGE_EVIDENCE` |
| PDF Page Keyword Evidence | `actions/pdf_page_keyword_evidence.py` | Build page-preserved keyword, phrase, marker, and frequency evidence for one PDF. | PDF evidence action |
| Run Folder Document Analysis | `actions/run_folder_document_analysis.py` | Run model-gated Stage-1 folder analysis from persisted page evidence with persistent retry around the AI call. | `PAGE_EVIDENCE_TO_FOLDER_KNOWLEDGE` |
| Run Issuer Document Taxonomy | `actions/run_issuer_document_taxonomy.py` | Generate broader issuer document taxonomy from folder-analysis issuers. | `FOLDER_ISSUERS_TO_DOCUMENT_TAXONOMY` |
| Enrich Stage-1 Inventory | `actions/enrich_stage1_inventory.py` | Conservatively enrich existing inventory rows from folder knowledge, issuer taxonomy, and the Document Library. | `FOLDER_KNOWLEDGE_TO_ENRICHED_INVENTORY` |
| Build Stage-1 Document Boundaries | `actions/build_stage1_document_boundaries.py` | Convert validated folder-analysis suspected page ranges into canonical `document_boundaries.json`. | `FOLDER_ANALYSIS_TO_DOCUMENT_BOUNDARIES` |
| Split Confirmed Document Boundaries | `actions/split_confirmed_document_boundaries.py` | Split confirmed Stage-1 boundary results into deterministic PDFs and split inventory rows. | `DOCUMENT_BOUNDARIES_TO_SPLIT_DOCUMENTS` |
| Format Folder Analysis Report | `actions/format_folder_analysis_report.py` | Format validated folder-analysis JSON, inventory, split, and runtime summaries into a human report. | Stage-1 report generation |
| Build Stage-1 Runtime Summary | `actions/build_stage1_runtime_summary.py` | Summarize persisted AI job state safely for the folder report. | Report formatting |

---

# Orsi Brain And Registration

| Action | Python Module | Purpose | Primary Use |
|--------|---------------|---------|-------------|
| Initialize Orsi Brain | `actions/initialize_orsi_brain.py` | Create and validate Orsi Brain identity, registry, knowledge folders, cache, incoming, config, and logs. | Registration actions |
| Load Managed Folder Context | `actions/load_managed_folder_context.py` | Load read-only managed-folder identity and standard paths. | Managed-folder pipelines |
| Initialize Folder Registration Request | `actions/initialize_folder_registration_request.py` | Create a human-owned registration request template. | Registration-request pipeline |
| Register Managed Folder | `actions/register_managed_folder.py` | Register a human-approved folder with Orsi Brain and write folder identity. | Direct and request registration |
| Register Managed Folder From Request | `actions/register_managed_folder_from_request.py` | Validate and execute a human-approved registration request JSON. | `FOLDER_REGISTRATION_REQUEST_TO_MANAGED_FOLDER` |

---

# Document Knowledge

| Action | Python Module | Purpose | Primary Use |
|--------|---------------|---------|-------------|
| Document Library | `actions/document_library.py` | Load and normalize German document-type library data. | Stage-1 enrichment and layout-boundary detection |

---

# Layout Learning And Layout Execution

| Action | Python Module | Purpose | Primary Use |
|--------|---------------|---------|-------------|
| Select Issuer Layout Specimens | `actions/select_issuer_layout_specimens.py` | Select conservative issuer-layout specimen candidates from folder knowledge and inventory. | `FOLDER_KNOWLEDGE_TO_ISSUER_SPECIMEN_CANDIDATES` |
| Analyze Issuer Layout Specimens | `actions/analyze_issuer_layout_specimens.py` | Call Gemini for issuer-layout analysis and validate schema 1.1 output. | `APPROVED_ISSUER_SPECIMENS_TO_LAYOUT_KNOWLEDGE` |
| Merge Issuer Layout Candidates | `actions/merge_issuer_layout_candidates.py` | Merge validated layout candidates into permanent layout knowledge with executable fingerprints and versioning. | Layout-knowledge pipelines |
| Execute Layout Extraction | `actions/execute_layout_extraction.py` | Execute machine-readable field extraction rules without AI. | Layout-boundary detection |
| Detect Document Boundaries From Layout | `actions/detect_document_boundaries_from_layout.py` | Detect logical document boundaries by applying issuer layout rules to PDF pages. | `LAYOUT_KNOWLEDGE_TO_DOCUMENT_BOUNDARIES` |

---

# Final Inventory And Renaming

| Action | Python Module | Purpose | Primary Use |
|--------|---------------|---------|-------------|
| Build Final Inventory | `actions/build_final_inventory.py` | Build managed-folder logical document inventory from initial inventory, boundaries, and split inventory. | `MANAGED_FOLDER_TO_FINAL_INVENTORY` |
| Build Document Rename Plan | `actions/build_document_rename_plan.py` | Build a safe dry-run rename plan from the final inventory. | `FINAL_INVENTORY_TO_DOCUMENT_RENAMES` |
| Apply Document Rename Plan | `actions/apply_document_rename_plan.py` | Apply approved rename-plan rows with no overwrite behavior and audit output. | `FINAL_INVENTORY_TO_DOCUMENT_RENAMES` |

---

# Low-Level Detection And Legacy-Compatible Utilities

These modules are present in the active repository. Some are used by current
actions; others are retained as experimental or legacy-compatible utilities.
They were not archived in this audit because no module was safely verified as
obsolete.

| Action | Python Module | Purpose | Current Use |
|--------|---------------|---------|-------------|
| First Pass Detection | `actions/first_pass_detection.py` | Extract and classify first-page text signals for unknown documents. | Used by `build_inventory.py` and `discover_folder_knowledge.py` |
| Keyword Detector | `actions/keyword_detector.py` | Detect general and folder-rule keyword signals. | Used by `build_inventory.py` |
| Detect Layout | `actions/detect_layout.py` | Detect first-page layout hints from PDF text. | Used by `build_inventory.py` |
| Document Splitter | `actions/document_splitter.py` | Low-level PDF page-range writing and legacy split-boundary helper. | `write_pdf_page_range` is used by Stage-1 splitting |
| Document Boundary Detector | `actions/document_boundary_detector.py` | Earlier universal logical-document boundary detector. | Legacy backend compatibility only |
| Update Inventory Boundary | `actions/update_inventory_boundary.py` | Persist earlier boundary detector results into inventory CSV. | Legacy backend compatibility only |
| Discover Folder Knowledge | `actions/discover_folder_knowledge.py` | Earlier folder knowledge discovery helper. | No current pipeline import found |
| Document Layout Analysis | `actions/document_layout_analysis.py` | Experimental visual/text layout analysis routines. | No current pipeline import found |
| Layout Discovery | `actions/layout_discovery.py` | Experimental first-page PDF layout grouping. | No current pipeline import found |
| Visual Layout | `actions/visual_layout.py` | Experimental visual layout discovery utilities. | No current pipeline import found |

---

# Audit Notes

- No action implementation files were modified during this documentation audit.
- No action files were archived because none were safely verified obsolete.
- The modules listed as legacy-compatible or experimental should be reviewed in
  a future cleanup after the legacy backend archive decision is completed.

---

# Relationship To Pipelines

```text
Frontend
      │
      ▼
Backend Orchestrator
      │
      ▼
Pipelines
      │
      ▼
Actions
      │
      ▼
Shared runtime utilities
```

Actions may be reused by multiple pipelines, backend services, workbench tools,
or future automation. Pipelines remain the workflow boundary.
