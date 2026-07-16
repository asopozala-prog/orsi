# FOLDER_TO_INITIAL_INVENTORY

Pipeline ID:
`FOLDER_TO_INITIAL_INVENTORY`

Input:
User-approved target folder after preview

Output:
`_orsi/inventory.csv`

Existing artifact reused:
`_orsi/folder_tree.txt`

Data types:
filesystem metadata
CSV inventory
structured Python dictionary / API JSON

Technique:
recursive file inventory
stable local file identifiers
lightweight PDF metadata inspection

Components:
`actions/build_initial_folder_inventory.py`
`actions/build_inventory.py`
`actions/inspect_folder_preview.py`
`orsi/backend/inspection_service.py`

External AI:
None

Human involvement:
approve deeper inspection after preview

Side effects:
creates or replaces `_orsi/inventory.csv`
does not rebuild `folder_tree.txt` by default
does not modify source files

Status:
Canonical

Exact manual command:

```bash
python3 -m actions.build_initial_folder_inventory "/path/to/target/folder"
```

Executable orchestrator:

Python module:
`pipelines.folder_to_initial_inventory`

Public function:
`run_folder_to_initial_inventory`

Exact manual command:

```bash
python3 -m pipelines.folder_to_initial_inventory "/path/to/target/folder"
```
