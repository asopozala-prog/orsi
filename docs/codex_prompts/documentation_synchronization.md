We are working in:

/Users/kugel/AI-File-Steward

Task:

Synchronize the pipeline and action documentation with the current repository.

Ground truth:

- Python files
- Current pipeline modules
- Current action modules
- Existing documentation under:
  docs/pipelines/
  docs/actions_index.md

Work in this order.

1. Audit every active pipeline.
   - Verify the Python module exists.
   - Verify the corresponding documentation exists.
   - Identify missing documentation.
   - Identify obsolete pipeline documents.

2. After the audit, update the individual pipeline documentation files so they accurately describe the current implementation.

3. Update:

   docs/pipelines/orsi_pipeline_index.md

   so it matches the current active pipelines.

4. Audit every reusable action.
   - Verify the action exists.
   - Identify obsolete actions.

5. After the audit, update:

   docs/actions_index.md

   so it matches the current active actions.

6. If any pipeline or action is verified obsolete, archive it and update the indexes accordingly.

Validation

Report:

- files updated
- files archived
- pipeline additions
- pipeline removals
- action additions
- action removals
- inconsistencies discovered

Do not modify pipeline or action implementation code.

This task is documentation synchronization only.