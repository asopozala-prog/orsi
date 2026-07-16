# FOLDER_TO_INSPECTION_PREVIEW

Pipeline ID:
`FOLDER_TO_INSPECTION_PREVIEW`

Input:
Unknown local folder

Outputs:
`_orsi/folder_tree.txt`
preview metadata
estimated inspection runtime
PDF workload summary

Data types:
filesystem paths
plain-text folder tree
structured Python dictionary / API JSON

Technique:
recursive filesystem traversal
file-type counting
lightweight PDF page counting
rule-based runtime estimation

Components:
`actions/inspect_folder_preview.py`
`actions/folder_tree_builder.py`
`orsi/backend/inspection_service.py`

External AI:
None

Human involvement:
select folder
review preview
approve or stop before deeper inspection

Side effects:
creates or updates `_orsi/folder_tree.txt`
does not create inventory
does not modify source files

Status:
Canonical

Exact manual command:

```bash
python3 -m actions.inspect_folder_preview "/path/to/target/folder"
```

Executable orchestrator:

Python module:
`pipelines.folder_to_inspection_preview`

Public function:
`run_folder_to_inspection_preview`

Exact manual command:

```bash
python3 -m pipelines.folder_to_inspection_preview "/path/to/target/folder"
```
