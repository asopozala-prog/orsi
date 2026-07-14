# Orsi

> A local-first AI document understanding engine for large administrative document collections.

---

# Vision

Orsi is a long-term AI engineering project exploring how lightweight local AI systems can gradually organize, understand, and maintain knowledge from large personal and professional document collections.

Rather than replacing human judgment, Orsi prepares reliable local knowledge that future AI systems can reason upon.

---

# Why Orsi?

Many people accumulate years of administrative documents that eventually become difficult to navigate.

Typical collections include:

- Contracts
- Certificates
- Invoices
- Insurance documents
- Government letters
- Tax documents
- Mixed scanned and digital PDFs
- Multilingual document collections

Searching manually is slow.

Cloud services often require uploading sensitive documents.

Orsi is designed to work locally, allowing users to organize and understand their own document collections while keeping complete control of their data.

---

# Design Philosophy

Orsi follows several engineering principles.

- Local-first
- Ground Truth before assumptions
- Evidence before inference
- One script = one responsibility
- Small reusable pipelines
- Python validates before AI reasons
- Modular architecture over monolithic agents

The project values reliability over speed.

Like a slow snail, Orsi quietly explores document collections, gradually transforming unstructured files into structured local knowledge with minimal human attention.

---

# Current Capabilities

Current development focuses on folder-level understanding.

Implemented capabilities include:

- Folder inspection and workload estimation
- Folder tree generation
- Inventory generation
- Full PDF page evidence extraction
- AI-assisted folder understanding
- Structured folder knowledge generation

These components form reusable pipelines that can be combined into larger workflows.

---

# Architecture

```
actions/
    reusable Orsi operations

shared/
    reusable technical libraries

orsi/
    application layer

docs/
    architecture and pipeline documentation
```

Experimental ideas are first developed and verified. Only after verification are they promoted into the permanent toolbox as reusable components and documented pipelines.

---

# Long-Term Direction

Orsi is currently developed as a research prototype.

The long-term goal is to become a lightweight local AI infrastructure capable of supporting administrative and professional workflows by providing reliable local knowledge to higher-level AI reasoning and automation systems.

Rather than being a single application, Orsi is intended to evolve into a collection of reusable Python components that can be assembled into more advanced local AI systems.

Future development will focus on:

- deeper document understanding
- reusable knowledge pipelines
- local AI reasoning
- document layout learning
- long-term local knowledge maintenance
- modular automation workflows

---

# Project Status

This repository represents an active engineering portfolio.

The architecture, pipelines, and capabilities continue to evolve as the project grows.

---

# Mushroom House AI Studio

Orsi is the first major software project developed under the Mushroom House AI Studio.

The studio explores how humans and AI can collaboratively design reliable, local-first software systems through iterative engineering, experimentation, and practical automation.

Rather than optimizing only for speed, Mushroom House AI Studio emphasizes long-term maintainability, modular design, and trustworthy knowledge generation.

The philosophy is simple:

> Build slowly. Verify carefully. Reuse everything.