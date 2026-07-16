# FOLDER_KNOWLEDGE_TO_ISSUER_SPECIMEN_CANDIDATES

Purpose:
Create conservative issuer-layout specimen candidates from managed-folder
folder knowledge and inventory.

Inputs:
- `<target>/_orsi/folder_knowledge/folder_analysis_result.json`
- `<target>/_orsi/inventory.csv`

Output:
`<target>/_orsi/folder_knowledge/issuer_layout_specimen_candidates.json`

Human approval boundary:
This pipeline does not approve specimens. The user must inspect the candidate
JSON and create:
`<target>/_orsi/requests/issuer_layout_specimens_approved.json`

Components:
- `actions/select_issuer_layout_specimens.py`
- `pipelines/folder_knowledge_to_issuer_specimen_candidates.py`

Public function:
`run_folder_knowledge_to_issuer_specimen_candidates`

CLI:
```bash
python3 -m pipelines.folder_knowledge_to_issuer_specimen_candidates \
  "/path/to/target/folder"
```

External AI:
None

Side effects:
Creates `_orsi/requests/` when needed and writes the candidate JSON. Does not
modify PDFs, inventory, folder analysis, or layout knowledge.

Schema:
The output remains compatible with the approved-specimen analyzer interface.

Status:
Experimental until tested on a second managed folder.
