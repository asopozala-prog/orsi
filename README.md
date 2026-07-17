# Orsi — AI File Steward

> An AI-assisted document stewardship system for transforming large, unstructured PDF collections into organized, verifiable, and searchable archives.

---

# Vision

Orsi is designed to help people manage large collections of scanned and digital documents through a combination of deterministic engineering and carefully applied artificial intelligence.

Rather than relying entirely on AI, Orsi follows a **Ground Truth first** philosophy:

- deterministic methods are preferred whenever possible
- AI is used only where deterministic methods reach their limits
- every AI-assisted decision remains inspectable
- important operations remain transparent and reproducible

The project aims to make document organization trustworthy, scalable, and understandable rather than fully autonomous.

---

# Current Project Status

Orsi is an actively developed application.

The current implementation includes:

- operational backend
- web frontend
- modular processing pipelines
- action-based architecture
- managed folder registration
- document inventory generation
- document boundary detection
- document splitting
- rename planning
- rename execution
- OCR integration
- Gemini-assisted analysis
- progress tracking
- resume capability
- manual operator tools

The repository has evolved beyond a proof of concept into a functioning engineering platform.

---

# Core Design Principles

## Ground Truth Before Assumptions

Every engineering decision begins with verified information.

The system prefers:

- filesystem inspection
- inventory records
- metadata
- deterministic parsing

before invoking AI.

Unknown information is treated as **unknown**, never guessed.

---

## AI as an Assistant

Artificial intelligence assists the workflow.

It does not replace engineering.

AI is primarily used for:

- semantic understanding
- difficult document interpretation
- classification
- extraction where deterministic parsing is insufficient

---

## Modular Architecture

Each processing step has one responsibility.

The project separates:

- Actions
- Pipelines
- Shared Services
- API Layer
- User Interface

This allows workflows to evolve without tightly coupling components.

---

# Architecture

```
                Web Frontend
                      │
                      ▼
                 Backend API
                      │
          ┌───────────┴───────────┐
          │                       │
      Manual Tools           Processing Pipelines
          │                       │
          ▼                       ▼
      Action Modules ─────► Shared Services
          │                       │
          └───────────┬───────────┘
                      ▼
               AI Providers
                OCR Services
             Gemini Integration
                      │
                      ▼
               Managed Documents
```

---

# Repository Structure

```
backend/
    API
    Actions
    Pipelines
    Shared Services

frontend/
    Web user interface

manual_tools/
    User-invoked utilities

docs/
    Engineering documentation

tests/
    Automated testing

workbench/
    Experimental development

archive/
    Historical implementations
```

---

# Main Features

## Managed Folders

Orsi processes only registered folders.

Each managed folder has a unique identity and metadata.

This provides reproducible processing and prevents accidental operations on unrelated files.

---

## Inventory Generation

The inventory serves as the canonical representation of documents inside a managed folder.

Matching always prioritizes verified inventory information over heuristic filename matching.

---

## Document Boundary Detection

Large PDF scans can be analysed to determine logical document boundaries.

Detected boundaries become the basis for later splitting and classification.

---

## Document Splitting

Documents can be separated into individual files using verified page boundaries.

---

## Rename Planning

Before any files are renamed, Orsi generates a rename plan.

The user can inspect the plan before execution.

---

## Rename Execution

Approved rename plans are executed as deterministic filesystem operations.

---

## OCR Integration

OCR data can be incorporated into processing workflows to improve downstream document understanding.

---

## Gemini Integration

Gemini is used for document understanding tasks that cannot be solved reliably through deterministic methods alone.

Typical use cases include:

- semantic interpretation
- difficult classification
- structured extraction

AI outputs remain reviewable.

---

# Manual Tools

Manual tools allow users to perform focused operations without running an entire processing pipeline.

Current tools include:

## Merge PDFs

Combines multiple PDF files into a single document.

---

## File Information

Displays verified information about a managed file, including metadata and inventory-related information.

---

# Processing Pipeline

A typical Stage 1 workflow is:

```
Register Folder

↓

Build Inventory

↓

OCR (optional)

↓

Boundary Detection

↓

Split Documents

↓

Classification

↓

Rename Planning

↓

User Review

↓

Rename Execution

↓

Complete
```

Each stage records progress and can be resumed if interrupted.

---

# AI Philosophy

AI is deliberately constrained.

The project follows three rules:

1. Verify first.
2. Ask AI only when necessary.
3. Keep AI outputs inspectable.

This balance provides better reliability than treating AI as an infallible decision maker.

---

# Development Philosophy

The project follows several engineering principles.

- One module, one responsibility.
- Ground Truth before assumptions.
- Small, testable components.
- Explicit pipelines.
- Human-reviewable AI decisions.
- Reproducible processing.
- Incremental development.

---

# Running the Project

Typical development consists of:

1. Install Python dependencies.
2. Configure environment variables.
3. Start the backend.
4. Start the frontend.
5. Register a managed folder.
6. Execute processing pipelines or manual tools.

(Refer to project documentation for environment-specific setup.)

---

# Testing

The repository includes automated testing for core components.

Testing focuses on:

- actions
- pipelines
- shared services
- backend APIs

Development follows an incremental verification approach where small changes are tested before larger milestones.

---

# Documentation

Engineering documentation is maintained separately from source code.

Documentation includes:

- architecture
- development notes
- implementation decisions
- debugging history
- workflow descriptions

The documentation is intended to preserve engineering reasoning rather than only final results.

---

# Roadmap

Future development includes:

- additional manual tools
- richer AI-assisted workflows
- improved document understanding
- expanded review interfaces
- workflow customization
- continued modularization

---

# Project Philosophy

Orsi is not intended to automate people out of the loop.

It is designed to make complex document stewardship:

- understandable
- inspectable
- reliable
- scalable

The objective is to combine deterministic software engineering with carefully constrained artificial intelligence to build systems that users can trust.