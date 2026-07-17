# FOLDER_ISSUERS_TO_DOCUMENT_TAXONOMY

## Purpose

This Stage-1 pipeline creates a broader issuer document taxonomy from the
issuers already observed in `folder_analysis_result.json`.

It is a separate Gemini call from folder knowledge. Folder knowledge describes
what was observed in the current folder; this taxonomy asks for reusable
background knowledge about the document types normally associated with those
issuers and issuer categories.

## Inputs

Default input:

```text
<target>/_orsi/folder_knowledge/folder_analysis_result.json
```

Only the following fields are sent to the prompt:

```json
[
  {
    "issuer": "Issuer name",
    "issuer_category": "Issuer category"
  }
]
```

Observed folder evidence, PDF text, prompts from other jobs, inventory rows, and
personal document contents are not sent by this pipeline.

## Output

Default output:

```text
<target>/_orsi/folder_knowledge/issuer_document_taxonomy.json
```

Schema:

```json
{
  "schema_version": "1.0",
  "issuers": [
    {
      "issuer": "Issuer name",
      "issuer_category": "Issuer category",
      "possible_document_types": [
        {
          "document_type": "German document type",
          "primary_recognition_term": "Single strongest recognition term"
        }
      ]
    }
  ]
}
```

The output is written atomically after structural validation. If the canonical
JSON content is unchanged, the file is left untouched.

## Validation

Python validates only structural guarantees:

- `schema_version` is exactly `1.0`.
- the returned issuer count matches the input issuer count.
- every input issuer appears exactly once.
- issuer names and issuer categories match the input values exactly.
- duplicate returned issuers are rejected.
- each issuer has a `possible_document_types` list.
- each document type has non-empty `document_type` and
  `primary_recognition_term` strings.
- duplicate document types within one issuer are rejected after conservative
  normalization.

No semantic validation, inventory enrichment, matcher update, boundary update,
or merge into other folder knowledge is performed by this pipeline.

## AI Retry

The Gemini request is executed through the shared persistent AI job runner.
Only the model request is inside the retry loop; prompt construction, JSON
parsing, validation, and filesystem writes are outside the retry loop.

State file:

```text
<target>/_orsi/ai_jobs/issuer_document_taxonomy.json
```

Task group:

```text
stage1_issuer_document_taxonomy
```

Job name:

```text
issuer_document_taxonomy
```

API key environment variable:

```text
GEMINI_ISSUER_TAXONOMY_API_KEY
```

Retry policy:

```text
interval_seconds=300
max_attempts=24
max_duration_seconds=7200
```
