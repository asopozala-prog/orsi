# Orsi

> A local-first AI document stewardship platform that transforms large administrative document collections into reliable, structured knowledge while keeping all data under the user's control.

---

# Vision

Orsi is a long-term AI software development project exploring how lightweight local AI systems can gradually organize, understand, and maintain large personal and professional document collections.

Rather than replacing human judgment, Orsi builds reliable local knowledge that future AI systems can safely reason upon.

The project focuses on creating reusable software components that combine deterministic Python, human oversight, and AI-assisted knowledge acquisition into a trustworthy document management system.

---

# Why Orsi?

Many people accumulate years of administrative documents that eventually become difficult to navigate.

Typical collections include:

- Bank statements
- Contracts
- Certificates
- Invoices
- Insurance documents
- Government letters
- Tax documents
- Mixed scanned and digital PDFs
- Multilingual document collections

Searching manually is slow.

Cloud services often require uploading sensitive personal information.

Orsi is designed to work locally, allowing users to organize, understand, and maintain their own document collections while keeping complete control of their data.

---

# Design Philosophy

Orsi follows several engineering principles.

- Local-first
- Ground Truth before assumptions
- Evidence before inference
- One script = one responsibility
- Small reusable components
- Python validates before AI reasons
- Human approval before permanent knowledge
- Modular architecture over monolithic agents

Reliability is valued over speed.

Like a slow snail, Orsi quietly explores document collections, gradually transforming unstructured files into structured local knowledge with minimal human attention.

---

# Current Capabilities

The current development stage establishes Orsi's permanent document understanding foundation.

Implemented capabilities include:

- Folder inspection and workload estimation
- Folder tree generation
- Inventory generation
- Full PDF page evidence extraction
- AI-assisted folder understanding
- Human-readable folder reports
- Folder registration and identity management
- Issuer specimen selection
- Executable document layout learning
- Permanent issuer layout knowledge
- German document library integration
- Reusable Actions and Pipelines architecture

These components form reusable pipelines that can later support more advanced document processing and automation.

---

# Engineering Architecture

Orsi is developed using a layered software architecture.

```
Workbench
        │
        ▼
Reusable Actions
        │
        ▼
Reusable Pipelines
        │
        ▼
Backend Orchestrator (future)
        │
        ▼
Frontend (future)
```

New ideas are first explored in the Workbench.

After validation, reusable logic is promoted into permanent **Actions**.

Actions are assembled into reusable **Pipelines**.

Future backend services will orchestrate pipelines automatically, while the frontend provides visualization, review, and human approval.

This architecture allows the same Actions and Pipelines to be reused by future software projects.

---

# AI Governance

Artificial intelligence is one component of the system—not the system itself.

Orsi follows a simple governance model:

```
AI proposes
        │
        ▼
Python validates
        │
        ▼
Human approves permanent knowledge
        │
        ▼
Python executes
```

AI contributes knowledge.

Python remains responsible for validation, execution, persistence, and system integrity.

Human approval remains the boundary before permanent knowledge becomes part of the managed repository.

---

# Repository Structure

```
actions/
    reusable business operations

pipelines/
    reusable workflows composed from Actions

shared/
    shared infrastructure and AI utilities

orsi/
    application layer

workbench/
    experimental prototypes

docs/
    methodology, architecture, indexes, and pipeline documentation
```

Experimental ideas are developed inside the Workbench.

Only validated implementations are promoted into the permanent architecture.

---

# Long-Term Direction

Orsi is currently developed as an engineering research project.

Its long-term goal is to become a lightweight local AI infrastructure capable of supporting administrative and professional workflows through reliable local knowledge.

Future development includes:

- document boundary detection
- automatic document splitting
- logical document inventory
- intelligent document renaming
- reusable knowledge pipelines
- long-term knowledge maintenance
- local AI reasoning
- modular automation workflows
- backend orchestration
- human review interface

Rather than becoming a single monolithic application, Orsi is intended to evolve into a collection of reusable software components that can be assembled into increasingly capable local AI systems.

---

# Project Status

The core architecture has now been established.

Current engineering focuses on expanding reusable Actions, reusable Pipelines, and permanent document knowledge while maintaining a stable software architecture.

The repository represents an active engineering portfolio and continues to evolve through iterative development, validation, and refinement.

---

# Mushroom House AI Studio

Orsi is the first major software project developed under Mushroom House AI Studio.

The studio explores how humans and AI can collaboratively build reliable, local-first software systems through practical engineering, experimentation, and reusable software design.

The engineering practices developed during Orsi are intended to become a reusable software development methodology for future AI-enabled systems.

The philosophy is simple:

> **Build slowly. Verify carefully. Reuse everything.**