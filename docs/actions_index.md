# Orsi Actions Index

**Purpose**

This document is the master index of every reusable Action in Orsi.

Actions are the permanent universal toolbox used by pipelines, backend orchestration, automation, and future software.

Each Action has:

- a permanent Action Number (Axx)
- one Python module
- one responsibility
- no workflow orchestration

Action numbers never change.

---

# Action Statistics

| Category | Count |
|----------|------:|
| Permanent Actions | 11 |
| Experimental Actions | 0 |
| Archived Actions | 0 |

Last Updated:

2026-07-16

---

# A01–A02  Orsi Brain

| No. | Action | Python Module | Purpose | Status |
|------|--------|---------------|---------|--------|
| A01 | Initialize Orsi Brain | actions/initialize_orsi_brain.py | Creates and validates the Orsi Brain structure and registry. | Stable |
| A02 | Load Managed Folder Context | actions/load_managed_folder_context.py | Loads and validates managed-folder identity and context. | Stable |

---

# A03  Document Knowledge

| No. | Action | Python Module | Purpose | Status |
|------|--------|---------------|---------|--------|
| A03 | Document Library | actions/document_library.py | Provides access to the German Document Library and document metadata. | Stable |

---

# A04–A06  Layout Learning

| No. | Action | Python Module | Purpose | Status |
|------|--------|---------------|---------|--------|
| A04 | Select Issuer Layout Specimens | actions/select_issuer_layout_specimens.py | Selects representative PDFs for each issuer using deterministic ranking. | Stable |
| A05 | Analyze Issuer Layout Specimens | actions/analyze_issuer_layout_specimens.py | Calls Gemini to generate executable layout schema and validates the response. | Stable |
| A06 | Merge Issuer Layout Candidates | actions/merge_issuer_layout_candidates.py | Merges validated layouts into permanent layout knowledge with versioning and provenance. | Stable |

---

# A07–A08  Layout Execution

| No. | Action | Python Module | Purpose | Status |
|------|--------|---------------|---------|--------|
| A07 | Execute Layout Extraction | actions/execute_layout_extraction.py | Executes executable layout rules without AI. | Stable |
| A08 | Detect Document Boundaries | actions/detect_document_boundaries_from_layout.py | Detects logical document boundaries using layout knowledge. | Stable |

---

# A09  Inventory

| No. | Action | Python Module | Purpose | Status |
|------|--------|---------------|---------|--------|
| A09 | Build Final Inventory | actions/build_final_inventory.py | Builds the permanent logical document inventory. | Stable |

---

# A10–A11  Renaming

| No. | Action | Python Module | Purpose | Status |
|------|--------|---------------|---------|--------|
| A10 | Build Document Rename Plan | actions/build_document_rename_plan.py | Creates a safe rename plan without modifying files. | Stable |
| A11 | Apply Document Rename Plan | actions/apply_document_rename_plan.py | Applies approved rename plans and updates inventory paths. | Stable |

---

# Action Naming Rules

Actions follow:

**Verb + Object**

Examples:

- initialize_orsi_brain
- merge_issuer_layout_candidates
- build_final_inventory
- apply_document_rename_plan

One Action = One Responsibility.

Actions never orchestrate workflows.

---

# Relationship to Pipelines

```
Workbench
      │
      ▼
Actions (Universal Toolbox)
      │
      ▼
Pipelines (Workflow)
      │
      ▼
Backend Orchestrator
      │
      ▼
Frontend
```

Actions may be reused by:

- multiple pipelines
- backend automation
- future AI systems
- standalone utilities

Pipelines compose Actions.

Backend composes Pipelines.

Frontend interacts with Backend.