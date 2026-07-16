# FINAL_INVENTORY_TO_DOCUMENT_RENAMES

Input:
Final managed-folder inventory.

Output:
`_orsi/folder_knowledge/document_rename_plan.json`

Technique:
Build a dry-run-first rename plan using the pattern
`issuer_documenttype_relevanttime.ext`. Rename application is explicit through
`--apply-renames`, processes only ready or collision-resolved entries, never
overwrites existing files, and records an audit JSON in `_orsi/history/`.

Rename safety:
Rows without reliable issuer, document type, or filename time value are held as
`uncertain` or `needs_rule`. Source multi-document rows are not renamed.

External AI:
None

Status:
Experimental
