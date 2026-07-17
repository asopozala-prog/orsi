# FOLDER_ANALYSIS_TO_DOCUMENT_BOUNDARIES

Purpose:
Convert Stage-1 Gemini folder-analysis suspected multi-document files into the
canonical `document_boundaries.json` schema used by the splitter.

Input:
`<target>/_orsi/folder_knowledge/folder_analysis_result.json`

Output:
`<target>/_orsi/folder_knowledge/document_boundaries.json`

Technique:
Gemini proposes suspected page ranges in `suspected_multi_document_files`.
Python resolves each filename by exact recursive filename match within the
target folder, excluding generated output folders. Exactly one source PDF match
is required. Python then validates that suspected units are sequential,
ordered, contiguous, non-overlapping, start at page 1, and end at the actual
PDF page count.

Confirmation rules:
Only complete, validated multi-document page partitions become
`confirmed_multi_document` with confidence `1.0`. Missing files, duplicate
filename matches, one-unit suggestions, gaps, overlaps, unreadable PDFs, or
partial page coverage become `uncertain` with confidence `0.0`.

Safety:
This pipeline does not use layout knowledge, document issue dates, document
identifiers, or learned extraction rules. It does not modify PDFs and does not
split files. Uncertain files remain for human review.

Primary components:
- `actions/build_stage1_document_boundaries.py`
- `pipelines/folder_analysis_to_document_boundaries.py`

Public function:
`run_folder_analysis_to_document_boundaries`

CLI:
```bash
python3 -m pipelines.folder_analysis_to_document_boundaries \
  "/path/to/folder"
```

External AI:
None

Status:
Experimental
