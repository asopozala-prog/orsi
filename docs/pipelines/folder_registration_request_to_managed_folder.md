# FOLDER_REGISTRATION_REQUEST_TO_MANAGED_FOLDER

Pipeline ID:
`FOLDER_REGISTRATION_REQUEST_TO_MANAGED_FOLDER`

Purpose:
Provide a human-editable registration decision point before a folder becomes managed by Orsi Brain.

Input:
managed repository root
target folder
`_orsi/folder_registration_request.json`

Outputs:
`orsi_brain/managed_folders.csv`
`<target>/_orsi/folder_identity.json`

Human interface:
`<target>/_orsi/folder_registration_request.json`

Machine identity:
`<target>/_orsi/folder_identity.json`

Data types:
filesystem paths
JSON request input
JSON identity records
CSV registry

Technique:
validated JSON request
human-provided namespace
existing UUID-based registration action

Components:
`actions/initialize_folder_registration_request.py`
`actions/register_managed_folder_from_request.py`
`actions/register_managed_folder.py`
`pipelines/folder_registration_request_to_managed_folder.py`

External AI:
None

Human involvement:
The human must explicitly set `approve_management=true` and provide `folder_code` and `display_name`.

Side effects:
May create a request template.
Registers the folder only after explicit approval.
Does not modify source documents.

Status:
Experimental

Executable orchestrator:

Python module:
`pipelines.folder_registration_request_to_managed_folder`

Public function:
`run_folder_registration_request_to_managed_folder`

Exact manual command:

```bash
python3 -m pipelines.folder_registration_request_to_managed_folder \
  "/path/to/managed/repository" \
  "/path/to/managed/repository/HI_Health_Insurance"
```

Example request JSON:

```json
{
  "schema_version": "1.0",
  "approve_management": true,
  "folder_code": "HI",
  "display_name": "Health Insurance",
  "human_notes": ""
}
```
