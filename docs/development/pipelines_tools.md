# Folder Knowledge Pipeline — July 2026

## Purpose

This milestone promotes the experimental Folder Knowledge pipeline into permanent reusable Orsi components.

The objective is to build a lightweight, machine-readable knowledge base for a folder before attempting document-specific extraction.

The pipeline must produce knowledge that is useful for both:
- humans (inspection and manual LLM conversations)
- future Orsi automation

---

# Design Principles

- Ground Truth before assumptions.
- One script = one responsibility.
- Prompt separated from execution.
- Python validates; LLM reasons.
- Local-first.
- Evidence before inference.
- Permanent components replace workbench experiments only after verification.

---

# Evolution

## V1

Input:
- first page only

Result:
- limited folder understanding
- detected only one suspected multi-document PDF

---

## V2

Improved first-page evidence.

Result:
- detected t- detected t- detected t- detected t- detected t- detected t- detected t- detected t- detected su- detected t- detected t- detected t- detable evidence - detected t- detected t- detected t- detected t- detected t- detected t- detected t- detected t- detectedd m- detected t- detected t- detected t- detected t- detected t- detected t-significantly more useful.

This version becomes the canonical implementation.

---

# Canonical Pipeline 1

PDF_FOLDER_TO_PAGE_EVIDENCE

Input

Folder containing PDFs.

Output

_orsi/folder_knowledge/pdf_page_evidence.txt

PuPuPuPuPuPuPuPuPuPuPuPueight page-lePuPuPuPuPuPuPuPuPuPuPuPueight PDF wPuPuPuPuPuPuPuPuPuPuPuPueight pagicPuPuPuPuPuPuPuPuPuPuPuPueight

shshshshshshshs_text.py

actions/pdf_page_keyword_evidence.py

actions/build_folder_pdf_evidence_report.py

Characteristics

- reads every page
- page markers
- page count
- keyword su- keyword su- keyw phrases
- deterministic text output

No external AI.

---

# Canonical Pipeline 2

PAGE_EVIDENCE_TO_FOLDER_KNOWLEDGE

Input

_orsi/folder_knowledge/pdf_page_evidence.txt

Outputs

_orsi/folder_report.txt

_orsi/folder_knowledge/folder_analysis_result.json

Purpose

Build folder-level knowledge from page evidence using an LLM.

Main components

shared/ai/prompts/folder_document_analysis_prompt.py

shared/ai/model_gate.py

actions/run_folder_document_analysis.py

Python remains the source of truth.

Gemini provides hypotheses.

Python validates:

- filenames
- page counts
- page ranges
- JSON schema
- document partition consistency- document partition consistency- document # F- document partition consistency- document partition consistency- document # F- document partition consistency- document partition coby Python.

folder_analysis_result.json

Folder-level machine knowledge.

file_knowledge.json

Persistent machine memory for future file investigations.

The file is intentionally lightweight and accumulates knowledge over time.

layout_knowledge.json

Reserved for Stage 2.

It will store hIt willviewed document layouts and extraction guidance.

---

# Why Prompt Separation

Prompts evPromptsequently.

Execution logic should remain stable.

Prompt changes must never require modifying the pipeline implementation.

---

# Why Workbench Was Used

Workbench allowed rapid experimentation.

Permanent componPnts were created only afPermanent componPnts were created refinemPermanent componPnts were creat successful end-to-end verification

Workbench remainsWas historical reference until archived.

---

# Future Direction

Stage 2 will introduce layout knowledge.

Representative documents will be manually reviewed.

Their structural layouts will become reusable machine knowledge for future inventory extraction.


## Managed document root

The Orsi software project and the managed document repository are intentionally separated.

Project source:

    /Users/kugel/AI-File-Steward

Managed document repository:

    /Users/kugel/Documents/Orsi-File-Steward

All production pipelines should operate on folders inside the managed document repository, never inside the software project itself.



# Manual Tools Architecture
Version: 1.0

Project:
AI-File-Steward

---

# Purpose

Manual Tools are user-initiated desktop operations.

Unlike Stage pipelines, they are not automatic workflows.

A Manual Tool performs exactly one clearly defined operation when the user requests it.

Examples:

- Merge PDFs
- File Information
- Split PDF (future)
- Read Document (future)

---

# Design Philosophy

Manual Tools follow the Mushroom House AI Studio Constitution.

Principles:

- Ground Truth before assumptions.
- One script = one responsibility.
- Read existing knowledge whenever possible.
- Never regenerate information that already exists.
- Small, testable modules.
- Local-first.

---

# Architecture

```
AI-File-Steward/

manual_tools/
    merge_pdfs.py
    file_information.py
    split_pdf.py              (future)
    read_document.py          (future)

orsi/
    backend/
    frontend/
    actions/
    pipelines/
```

Manual Tools live outside the `orsi` package because they are reusable desktop utilities.

Future projects (for example Kiron) can import the same tools.

---

# Technical Layers

Every Manual Tool consists of three layers.

## Layer 1

Frontend

Responsibilities

- display button
- collect user input
- send request
- display results

The frontend contains no business logic.

---

## Layer 2

Backend

Responsibilities

- receive request
- validate request
- call the correct manual tool
- return JSON

The backend contains no document-processing logic.

---

## Layer 3

Manual Tool

Located in

```
manual_tools/
```

Responsibilities

- perform one operation
- return structured results

Manual Tools are independent from

- HTML
- JavaScript
- FastAPI
- Finder
- Browser

This makes them reusable.

---

# Existing Manual Tools

## 1. Merge PDFs

Purpose

Merge multiple PDFs into one PDF.

Input

- selected PDF files
- output filename
- merge order

Output

- merged PDF

Characteristics

- deterministic
- no AI
- no OCR

---

## 2. File Information

Purpose

Display everything Orsi already knows about one file.

Read-only.

Input

- one selected file

Ground Truth

Filesystem

- current filename
- current path
- file size

Inventory

- original filename
- page count
- issuer
- document type

OCR Page Evidence

- page markers
- keywords
- repeated phrases
- page-level evidence
- stored OCR evidence

Output

One structured JSON object.

The tool never

- runs OCR
- calls AI
- modifies files
- reruns Stage 1
- updates inventory

---

# Managed Folder Rule

Manual Tools operate only inside registered Orsi-managed folders.

Ground Truth is

```
folder/_orsi/folder_identity.json
```

and

```
orsi_brain/managed_folders.csv
```

Browser state is never authoritative.

The backend verifies managed status.

---

# Data Flow

```
User

↓

Frontend

↓

Backend Endpoint

↓

manual_tools/<tool>.py

↓

Ground Truth

↓

JSON

↓

Frontend
```

---

# Development Rules

Every new Manual Tool should follow the same pattern.

1.

One script.

One responsibility.

---

2.

Business logic belongs only inside

```
manual_tools/
```

---

3.

Backend only routes requests.

---

4.

Frontend only collects input and displays output.

---

5.

Ground Truth is always preferred over regenerated data.

---

6.

Manual Tools must never modify Orsi knowledge unless modification is the explicit purpose of that tool.

---

# Future Manual Tools

Planned

- Split PDF
- Read Document
- Export Folder Snapshot
- Compare Documents
- Document Timeline
- Duplicate Finder

Each should reuse the same architecture.

---

# Summary

Manual Tools are reusable desktop utilities.

They are intentionally independent from the Orsi UI.

The UI can change.

The backend can change.

The Manual Tool should not need to change.

This separation keeps the tools reusable, testable, and suitable for future projects beyond Orsi.
