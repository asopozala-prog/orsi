# MANAGED_FOLDER_TO_FINAL_INVENTORY

Input:
Managed folder inventory plus optional
`_orsi/folder_knowledge/document_boundaries.json`.

Output:
`_orsi/inventory.csv`

Technique:
Rebuild the managed-folder inventory into a logical-document inventory while
preserving existing columns after the permanent column set when practical.
Existing inventory files are backed up to `_orsi/history/` before replacement
when content changes.

Permanent column order:
`file_id`, `folder_code`, `current_path`, `original_filename`,
`logical_source_path`, `source_page_range`, `file_type`, `size_bytes`,
`page_count`, `issuer`, `document_type`, `canonical_document_type`,
`document_issue_date`, `relevant_time_value`, `relevant_time_role`,
`document_number`, `layout_id`, `layout_version`, `text_source`,
`boundary_result`, `extraction_status`, `confidence`, `last_inspected_at`.

External AI:
None

Status:
Experimental
