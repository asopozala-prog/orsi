# Orsi Stage 1 Engine Architecture

## Purpose

Why Stage 1 exists.

## The Boundary of Python

What Python can reliably do.
What Python cannot reliably do.
Where experimentation stops.

## Engine vs Experiment

Stable Engine
- normalize_text
- tokenize
- text_similarity
- fingerprint
- PDF split
- inventory writer
...

Experimental Rules
- keyword extraction rules
- title extraction rules
- issuer extraction rules
- boundary restart rules
- scoring weights
...

Folder Knowledge
- issuer rules
- rename rules
- layout rules
- automation rules

## Active Modules

One table:

Module
Responsibility
Status
Notes

## Variable Classification

One master table:

Variable
Current Module
Category
Future Location
Reason

Categories:

ENGINE
TUNABLE
STAGE1_EXPERIMENT
FOLDER_KNOWLEDGE

## Refactoring Plan

Order of work.

## Decisions

A chronological log of architectural decisions and why we made them.

# Orsi Stage 1 Engine Architecture

## Purpose

Stage 1 prepares a large, chaotic, unknown folder for human inspection.

The folder may contain any kind of files. Stage 1 must reduce disorder, expose patterns, and record useful clues without assuming the folder’s domain.

The primary output is `inventory.csv`.

The inventory schema is canonical and must not be changed.

Fields such as:

* `issuer`
* `document_type`
* `document_number`
* `keywords`
* `issued_date_or_time_frame`

remain part of the universal schema.

They may contain candidates or remain empty when Python cannot produce reliable evidence.

---

## Stage 1 Working Principle

Stage 1 asks:

> What can ordinary Python reliably observe, extract, compare, and persist from an unknown folder without AI interpretation?

Python may:

* inspect filesystem metadata
* inspect folder structure
* detect duplicates
* compare filenames
* compare file sizes
* calculate hashes
* extract embedded PDF text
* use OCR when embedded text is unavailable
* extract recurring tokens and phrases
* identify candidate keywords
* extract date-shaped values
* extract identifier-shaped values
* calculate text fingerprints
* compare text similarity
* inspect page layout
* detect repeated headers and footers
* propose document boundaries
* persist all evidence into the inventory

When Python cannot perform an inference reliably, the tool records candidates or uncertainty and stops.

---

## Stable Tools and Experimental Variables

Every Stage 1 component must be separated into two parts.

### Stable Tool

The stable tool contains reusable operations.

Examples:

* text normalization
* tokenization
* frequency counting
* phrase counting
* similarity calculation
* OCR execution
* PDF rendering
* page-range calculation
* inventory writing
* PDF splitting
* rule loading
* evidence formatting

Once verified, stable tools should rarely change.

### Experimental Variables

Experimental variables contain rules that are expected to evolve through testing.

Examples:

* stopword lists
* keyword extraction rules
* minimum token length
* keyword ranking rules
* title candidate rules
* issuer candidate rules
* date patterns
* identifier patterns
* boundary restart patterns
* boundary score weights
* confidence thresholds
* OCR language settings

These variables must not be buried inside stable algorithms.

They must be stored separately so experiments can update them without rewriting the tools.

---

## Folder Knowledge

Folder knowledge is different from Stage 1 experimental variables.

Stage 1 experimental variables attempt to extract generic clues from unknown folders.

Folder knowledge contains verified knowledge learned later about one specific folder.

Examples:

* known issuers
* known document types
* known layouts
* rename rules
* classification rules
* automation rules

Folder knowledge belongs under the inspected folder’s Orsi knowledge area or inside a reusable Shelf.

---

## Variable Categories

| Category            | Meaning                                      | Change frequency | Example            |
| ------------------- | -------------------------------------------- | ---------------: | ------------------ |
| `ENGINE`            | Stable reusable algorithm                    |             Rare | normalize text     |
| `TUNABLE`           | Technical parameter                          |       Occasional | OCR crop ratio     |
| `STAGE1_EXPERIMENT` | Generic extraction rule under active testing |         Frequent | keyword ranking    |
| `FOLDER_KNOWLEDGE`  | Verified knowledge for one folder/domain     |  Folder-specific | known issuer names |

---

## Active Modules Under Review

| Module                                  | Current responsibility                             | Current concern                                                        |
| --------------------------------------- | -------------------------------------------------- | ---------------------------------------------------------------------- |
| `actions/build_inventory.py`            | Builds canonical inventory                         | Mixes orchestration with enrichment                                    |
| `actions/first_pass_detection.py`       | Extracts first-page text and candidates            | Candidate title and issuer logic became unreliable and domain-assisted |
| `actions/keyword_detector.py`           | Extracts general keywords and applies folder rules | Stable extraction mechanics and experimental vocabulary are mixed      |
| `actions/document_boundary_detector.py` | Detects logical document boundaries                | Generic comparison and domain restart vocabulary are mixed             |
| `actions/detect_layout.py`              | Runs supplied layout parsers                       | Generic hook, currently dormant                                        |
| `actions/update_inventory_boundary.py`  | Persists boundary summaries                        | Mostly stable                                                          |
| `actions/document_splitter.py`          | Splits approved document ranges                    | Mostly stable                                                          |

---

## Current Root Mistake

The previous implementation attempted to improve unreliable candidate-title and candidate-issuer detection by inserting document vocabulary directly into the Python tools.

This made the experiment appear more successful for known document domains, but it reduced universality.

The correction is not to remove text analysis.

The correction is to separate:

* reusable extraction mechanics
* evolving Stage 1 extraction variables
* later folder-specific knowledge

---

## Keyword Extraction Direction

Keyword extraction is a central Stage 1 experiment.

The stable keyword tool should know how to:

* normalize text
* tokenize text
* count tokens
* count phrases
* remove supplied stopwords
* rank candidates
* merge evidence sources
* apply supplied reference rules
* return keywords, scores, and evidence

The tool must not permanently own:

* stopword vocabulary
* priority keyword vocabulary
* domain keyword vocabulary
* folder-specific references
* ranking thresholds under active experimentation

Stage 1 keyword extraction rules will continue to evolve.

Later, the same stable tool may also compare extracted text against a folder knowledge base.

These are two modes:

1. candidate extraction from unknown content
2. reference matching against known folder knowledge

---

## Candidate Title and Issuer Boundary

Current experiments show that ordinary Python cannot reliably infer a true document title or issuer from unknown OCR text using generic layout and text heuristics alone.

Stage 1 should therefore distinguish between:

* `prominent_line_candidates`
* `header_line_candidates`
* `organisation_line_candidates`
* interpreted `document_type`
* interpreted `issuer`

Python may produce candidate lines and supporting evidence.

It must not silently convert weak candidates into verified titles or issuers.

The canonical inventory columns remain unchanged.

---

## Refactoring Order

### Phase 1 — Preserve Ground Truth

Capture representative current outputs for:

* inventory generation
* first-pass extraction
* keyword extraction
* boundary detection
* split creation

No behavior changes yet.

### Phase 2 — Keyword Detector

Separate:

* stable text-processing engine
* Stage 1 extraction variables
* folder-rule matching

Verify that existing outputs can still be reproduced from external variables.

### Phase 3 — First-Pass Detection

Separate:

* OCR and embedded-text extraction
* generic candidate-line extraction
* experimental title, issuer, date, and identifier rules

Replace unsupported title or issuer certainty with candidate evidence where necessary.

### Phase 4 — Boundary Detection

Separate:

* PDF reading
* OCR
* page comparison
* signal detection
* experimental restart patterns
* score weights and thresholds

Remove duplicate splitting responsibility from the detector after verifying the active splitter.

### Phase 5 — Inventory Integration

Keep the canonical schema unchanged.

Update `build_inventory.py` only as required to consume the separated tools and variables.

### Phase 6 — Verification

Run representative folders through the complete Stage 1 workflow.

Compare:

* inventory rows
* extracted candidates
* keywords
* duplicate clues
* text fingerprints
* boundary decisions
* split results

Document improvements, regressions, and unresolved Python limits.

---

## Immediate Next Step

Inspect `actions/keyword_detector.py` in full and produce a responsibility map containing:

* stable engine functions
* Stage 1 experimental variables
* folder-knowledge hooks
* current input and output schema
* dependencies on `first_pass_detection.py`
* dependencies from `build_inventory.py`

No code changes should occur until that map is verified.
