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




