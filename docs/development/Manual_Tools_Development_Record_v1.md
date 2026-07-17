# Manual Tools Development Record
Version: 1.0

Project
AI-File-Steward

Purpose

This document records the exact technical implementation of the Manual Tools subsystem.

This is an engineering recovery document.

Its purpose is:

- rebuild the subsystem
- debug failures
- remember dependencies
- remember Ground Truth
- avoid reverse engineering months later

------------------------------------------------------------
PROJECT STRUCTURE
------------------------------------------------------------

AI-File-Steward/

manual_tools/
    merge_pdfs.py
    file_information.py

orsi/
    backend/
        app.py
    frontend/
        index.html

actions/
    initialize_orsi_brain.py
    register_managed_folder.py

pipelines/
    folder_to_managed_folder_registration.py

launch_🐌_orsi.command

------------------------------------------------------------
MANUAL TOOL #1
------------------------------------------------------------

Merge PDFs

Implementation

manual_tools/merge_pdfs.py

Backend endpoints

POST

/api/manual/merge-pdfs/choose-files

POST

/api/manual/merge-pdfs/choose-output

POST

/api/manual/merge-pdfs

Purpose

Merge multiple PDFs into one PDF.

Frontend

index.html

Manual Action

Merge PDFs

Flow

Button

↓

Choose PDFs

↓

Choose Output

↓

POST /api/manual/merge-pdfs

↓

manual_tools.merge_pdfs()

↓

Merged PDF

------------------------------------------------------------
MANUAL TOOL #2
------------------------------------------------------------

File Information

Implementation

manual_tools/file_information.py

Main function

file_information()

Helper functions

value_or_none()

find_managed_folder()

inventory_paths()

read_inventory()

find_inventory_candidate()

match_inventory_row()

path_text_equal()

read_pdf_page_evidence()

evidence_section_for_file()

extract_section_values()

extract_page_sections()

line_value()

parse_int()

------------------------------------------------------------
BACKEND ENDPOINTS
------------------------------------------------------------

POST

/api/managed-folder/status

Purpose

Ground Truth verification.

Input

selected folder

Checks

folder/_orsi/folder_identity.json

↓

brain_registry_path

↓

managed_folders.csv

↓

folder_uuid

↓

current_path

↓

status == active

Returns

managed true / false

------------------------------------------------------------

POST

/api/manual/file-information/choose-file

Purpose

Choose one file

Validation

Only accepts files belonging to a verified managed folder.

------------------------------------------------------------

POST

/api/manual/file-information

Purpose

Execute File Information tool.

Calls

manual_tools.file_information()

Returns

JSON

------------------------------------------------------------
GROUND TRUTH
------------------------------------------------------------

Managed folder verification

folder

↓

_orsi/folder_identity.json

↓

brain_registry_path

↓

orsi_brain/managed_folders.csv

↓

folder_uuid

↓

current_path

↓

status == active

Only after this is true

↓

File Information is enabled.

------------------------------------------------------------
FILE INFORMATION
------------------------------------------------------------

Input

selected_file_path

Ground Truth

Filesystem

↓

Inventory

↓

OCR Page Evidence

↓

JSON

Filesystem

current filename

current path

file size

Inventory

original filename

page count

issuer

document type

OCR evidence

page markers

keywords

repeated phrases

page-level evidence

stored OCR evidence

------------------------------------------------------------
MATCHING STRATEGY
------------------------------------------------------------

The selected file may already be renamed.

Matching order

1

current_path

↓

2

logical_source_path

↓

3

original_filename

↓

4

filename fallback

Never fuzzy matching.

Inventory is always canonical.

------------------------------------------------------------
UI
------------------------------------------------------------

Frontend

orsi/frontend/index.html

Manual Action

File Information

Button

↓

managed-folder/status

↓

button enabled

↓

choose-file

↓

file-information

↓

render report

------------------------------------------------------------
REGISTRATION
------------------------------------------------------------

Registration pipeline

pipelines/

folder_to_managed_folder_registration.py

Calls

actions/

register_managed_folder.py

Registration writes

folder

↓

_orsi/folder_identity.json

Brain

↓

orsi_brain/

managed_folders.csv

------------------------------------------------------------
ORSI BRAIN
------------------------------------------------------------

Definitions

actions/

initialize_orsi_brain.py

Constants

BRAIN_IDENTITY_FILENAME

brain_identity.json

MANAGED_FOLDERS_FILENAME

managed_folders.csv

MANAGED_FOLDERS_HEADER

CSV schema definition

------------------------------------------------------------
STARTUP
------------------------------------------------------------

launch_🐌_orsi.command

↓

Uvicorn

↓

127.0.0.1:8000

------------------------------------------------------------
DEBUG MAP
------------------------------------------------------------

Symptom

File Information button disabled

Check

selected folder

↓

POST

/api/managed-folder/status

↓

folder_identity.json

↓

brain_registry_path

↓

managed_folders.csv

↓

status == active

------------------------------------------------------------

Symptom

Only filename returned

Check

inventory lookup

↓

matching strategy

↓

original filename

↓

OCR page evidence

------------------------------------------------------------

Symptom

Address already in use

Meaning

Existing Uvicorn process already running.

Do not launch a second server.

------------------------------------------------------------

Symptom

400 returned

Check

Selected file belongs to verified managed folder.

------------------------------------------------------------
REBUILD ORDER
------------------------------------------------------------

1

Create manual_tools/

↓

2

Implement merge_pdfs.py

↓

3

Implement file_information.py

↓

4

Backend endpoints

↓

5

Frontend wiring

↓

6

Ground Truth verification

↓

7

Validation

------------------------------------------------------------
DESIGN RULES
------------------------------------------------------------

Business logic

manual_tools/

Routing

backend/app.py

Presentation

frontend/index.html

Ground Truth

_orsi/

and

orsi_brain/

Never browser localStorage.

Never AI.

Never OCR.

Never rerun Stage 1.

Read existing knowledge.

Return structured JSON.