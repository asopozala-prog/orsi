# ISSUER_LAYOUT_CANDIDATES_TO_LAYOUT_KNOWLEDGE

Purpose:
Merge validated issuer-layout candidates into permanent managed-folder layout
knowledge.

Inputs:
- target folder
- schema 1.1 candidate JSON
- local folder identity at `_orsi/folder_identity.json`

Output:
`<target>/_orsi/folder_knowledge/layout_knowledge.json`

Technique:
- trusted folder namespace from folder identity
- deterministic permanent layout IDs
- semantic versioning by normalized issuer identity and executable fingerprint
- no fuzzy matching
- atomic merge
- provenance preservation

Permanent ID format:
`<folder_code>-<issuer-slug>-V<version>`

Versioning:
New issuers start at `V1`. Executable content is fingerprinted with SHA-256
over canonical UTF-8 JSON using sorted keys and compact separators. Identical
executable fingerprints are unchanged. Changed executable content for the same
normalized issuer creates `V2`, `V3`, and so on. Older versions and unrelated
issuer layouts are preserved.

Executable semantic comparison includes:
`issuer`, `language`, `issuer_anchors`, `page_role_rules`,
`document_type_signatures`, `field_extraction_rules`,
`document_number_policy`, `relevant_time_rule`, and `layout_variations`.

Executable semantic comparison excludes:
`review_status`, `knowledge_status`, `merged_at`, `source_candidate_path`,
`source_layout_id`, `specimens`, `layout_fingerprint`, and other provenance.

Review lifecycle:
A candidate-to-reviewed update with the same executable fingerprint updates the
existing permanent layout in place. It preserves `layout_id`, `layout_version`,
`source_layout_id`, and `knowledge_status`, and updates `review_status`,
`merged_at`, and `source_candidate_path`. It does not create `V2`.

Knowledge status:
Permanent layouts have `knowledge_status`. Allowed values are `candidate`,
`runtime_verified`, `stable`, and `deprecated`. Newly merged candidate and
reviewed layouts both start with `knowledge_status: candidate`; runtime
verification or stabilization happens later outside this merge pipeline.

Primary component:
`actions/merge_issuer_layout_candidates.py`

Executable orchestrator:
`pipelines/issuer_layout_candidates_to_layout_knowledge.py`

Public function:
`run_issuer_layout_candidates_to_layout_knowledge`

CLI:
```bash
python3 -m pipelines.issuer_layout_candidates_to_layout_knowledge \
  "/path/to/target/folder" \
  "/path/to/issuer_layout_schema_candidate.json"
```

External AI:
None

Human involvement:
The layout may remain candidate until later review or successful runtime
validation.

Side effects:
Creates or updates `layout_knowledge.json` only. Does not modify PDFs,
inventory, folder analysis, or the Brain registry.

Status:
Experimental
