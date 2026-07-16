# FOLDER_TO_MANAGED_FOLDER_REGISTRATION

Pipeline ID:
`FOLDER_TO_MANAGED_FOLDER_REGISTRATION`

Purpose:
Register a human-approved folder under the central Orsi Brain.

Input:
managed repository root
target folder
folder code
display name

Outputs:
`orsi_brain/brain_identity.json`
`orsi_brain/managed_folders.csv`
`<target>/_orsi/folder_identity.json`

Data types:
filesystem paths
JSON identity records
CSV registry

Technique:
UUID-based identity
human-readable folder namespace
atomic registry update

Components:
`actions/initialize_orsi_brain.py`
`actions/register_managed_folder.py`
`pipelines/folder_to_managed_folder_registration.py`

External AI:
None

Human involvement:
The human decides whether the folder should be managed and supplies the unique folder code and display name.

Side effects:
Creates Orsi Brain storage when missing.
Creates or updates folder identity and central registry.
Does not modify source documents.

Status:
Experimental

Executable orchestrator:

Python module:
`pipelines.folder_to_managed_folder_registration`

Public function:
`run_folder_to_managed_folder_registration`

Exact manual command:

```bash
python3 -m pipelines.folder_to_managed_folder_registration \
  "/path/to/managed/repository" \
  "/path/to/managed/repository/HI_Health_Insurance" \
  --folder-code HI \
  --display-name "Health Insurance"
```
