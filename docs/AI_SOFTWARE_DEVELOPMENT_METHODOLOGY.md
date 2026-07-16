# Mushroom House AI Studio
# AI Engineering Methodology

---

# Purpose

This document defines the engineering methodology used to develop AI software at Mushroom House AI Studio.

The methodology emphasizes:

- Ground Truth before assumptions.
- Reusable components.
- Small, testable modules.
- Human-governed AI.
- Local-first engineering.
- Continuous experimentation followed by structured promotion into production.

This document is intended to guide the development of all future AI systems, including Orsi and other projects.

---

# Architecture Layers

Every AI system is developed using the same layered architecture.

```
Workbench
        │
        ▼
Universal Actions
        │
        ▼
Pipelines
        │
        ▼
Backend Orchestrator
        │
        ▼
Frontend
        │
        ▼
User
```

Each layer has a different responsibility.

---

# Layer 1 — Workbench

Purpose:

Experiment rapidly.

Workbench is where new ideas are explored.

Characteristics:

- disposable
- experimental
- allowed to fail
- not production
- not reused directly

Workbench code is promoted only after validation.

---

# Layer 2 — Universal Actions

Purpose:

Create reusable building blocks.

Actions are the permanent toolbox.

Characteristics:

- one script
- one responsibility
- reusable
- no workflow orchestration
- callable from any pipeline
- callable from backend services
- callable from future software

Examples:

```
initialize_orsi_brain.py
document_library.py
merge_issuer_layout_candidates.py
build_final_inventory.py
```

Actions should never contain business workflows.

---

# Layer 3 — Pipelines

Purpose:

Compose Actions into complete workflows.

A pipeline defines:

- execution order
- validation between steps
- workflow inputs
- workflow outputs
- error handling

Pipelines should reuse Actions rather than duplicate logic.

Future projects may reuse existing pipelines or assemble new pipelines from the same Actions.

---

# Layer 4 — Backend Orchestrator

Purpose:

Automate long-running workflows.

Examples:

- scheduled jobs
- folder monitoring
- automation
- queue management
- workflow execution
- future API services

The backend orchestrates pipelines.

It should not duplicate pipeline logic.

---

# Layer 5 — Frontend

Purpose:

Provide human interaction.

Examples:

- review
- approval
- visualization
- monitoring
- manual control

The frontend should not contain business logic.

---

# Standard Development Workflow

Every new feature follows the same lifecycle.

```
Idea

↓

Workbench Prototype

↓

Testing

↓

Validation

↓

Promote to Universal Actions

↓

Compose into Pipeline

↓

Documentation

↓

Archive Workbench Prototype

↓

Production
```

Nothing skips validation.

---

# Documentation Structure

Each permanent component must be documented.

README

Project overview.

---

AI_ENGINEERING_METHODOLOGY.md

Engineering philosophy.

---

actions_index.md

Index of reusable Actions.

---

pipeline_index.md

Index of reusable Pipelines.

---

Pipeline Documentation

One Markdown document per pipeline.

---

Development Notes

Chronological engineering milestones and architecture decisions.

---

# Naming Conventions

## Actions

Verb + Object

Examples:

```
initialize_orsi_brain
build_final_inventory
merge_issuer_layout_candidates
apply_document_rename_plan
```

One Action = One Responsibility.

---

## Pipelines

Input

↓

Output

Examples:

```
FOLDER_TO_INITIAL_INVENTORY

PAGE_EVIDENCE_TO_FOLDER_KNOWLEDGE

FINAL_INVENTORY_TO_DOCUMENT_RENAMES
```

The name should describe the transformation.

---

# Promotion Rules

Experimental code belongs in Workbench.

Permanent code belongs in Actions and Pipelines.

A Workbench prototype is promoted only after:

- functionality is validated
- interfaces are stable
- documentation is written
- reusable logic is separated into Actions
- workflow is represented as a Pipeline

After promotion, the Workbench implementation should be archived.

---

# AI Governance

Artificial Intelligence assists the system.

Python governs the system.

General principles:

- AI proposes.
- Python validates.
- Human approves permanent knowledge.
- Ground Truth takes precedence over AI output.

AI should never become the source of truth without validation.

---

# Engineering Principles

- Ground Truth before assumptions.
- One script = one responsibility.
- Reuse before duplication.
- Small, testable modules.
- Local-first engineering.
- Automation before manual work.
- Human approval before permanent knowledge.
- Permanent code is independent of Workbench.
- Documentation evolves together with the software.

---

# Definition of Done

A feature is considered complete only when:

✓ Workbench prototype validated

✓ Universal Actions created

✓ Pipeline created

✓ Documentation completed

✓ Index updated

✓ Workbench archived

✓ Ready for backend orchestration

Only then is the feature considered part of the permanent system.