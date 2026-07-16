# APPROVED_ISSUER_SPECIMENS_TO_LAYOUT_KNOWLEDGE

Purpose:
Turn human-approved issuer specimens into permanent managed-folder layout
knowledge.

Inputs:
- target folder
- approved specimen file:
  `<target>/_orsi/requests/issuer_layout_specimens_approved.json`

Outputs:
- temporary validated Gemini schema:
  `<target>/_orsi/folder_knowledge/issuer_layout_schema_candidate.json`
- human analysis report:
  `<target>/_orsi/folder_knowledge/issuer_layout_analysis_report.txt`
- permanent layout knowledge:
  `<target>/_orsi/folder_knowledge/layout_knowledge.json`

Human approval boundary:
The approved specimen file must already exist. This pipeline does not select or
auto-approve rank-1 candidates.

Flow:
Approved specimen JSON goes through `actions/analyze_issuer_layout_specimens.py`.
The validated schema 1.1 candidate is then merged by
`actions/merge_issuer_layout_candidates.py`.

Components:
- `shared/ai/prompts/issuer_layout_analysis_prompt.py`
- `actions/analyze_issuer_layout_specimens.py`
- `actions/merge_issuer_layout_candidates.py`
- `pipelines/approved_issuer_specimens_to_layout_knowledge.py`

Public function:
`run_approved_issuer_specimens_to_layout_knowledge`

CLI:
```bash
python3 -m pipelines.approved_issuer_specimens_to_layout_knowledge \
  "/path/to/target/folder"
```

External AI:
Yes, through the local model gate task group `issuer_layout_analysis`.

Schema:
Gemini output must validate as executable issuer-layout schema 1.1, including
`document_number_policy`, `field_extraction_rules`, `relevant_time_rule`, and
named regex group `value`.

Side effects:
Writes the candidate schema, human report, and permanent layout knowledge only
after validation succeeds. Does not modify PDFs, inventory, backend, frontend,
or folder-analysis JSON.

Status:
Experimental until tested on a second managed folder.
