# AI Job Retry

Purpose:
Provide reusable persistent retry support for temporary AI failures without
changing provider clients or connecting existing pipelines yet.

Architecture:

```text
Pipeline
AI Job Runner
Model Gateway
Gemini / future providers
```

The provider client still performs one honest request. Retry behavior belongs
above it in `shared.ai.ai_job_runner`.

Retryable failures:
- HTTP 429 or rate-limit responses
- HTTP 503 or provider overload
- temporary timeout
- connection reset
- temporary DNS or transport failure
- provider unavailable

Terminal failures:
- missing API key or invalid configuration
- unknown task group
- authentication failure
- unsupported model
- invalid input file or malformed prompt input
- schema validation failure
- invalid JSON response
- business-rule validation failure
- unknown programming errors

Default policy:
`RetryPolicy(interval_seconds=300, max_attempts=24, max_duration_seconds=7200)`

Unlimited development mode:
- `max_attempts=0` means unlimited attempts
- `max_duration_seconds=0` means unlimited duration

State path:
Use `default_managed_folder_ai_job_path(target_folder, job_name)` for managed
folders. It returns:

```text
<target>/_orsi/ai_jobs/<job_name>.json
```

The runner creates `_orsi/ai_jobs/` only when writing state.

Safe state contents:
The state JSON stores job name, status, attempt count, timestamps, safe error
category/message, and next retry time. It must not store API keys, prompts, PDF
contents, raw responses, personal extracted data, or stack traces.

Restart/resume:
Existing `waiting_retry`, `running`, or `cancelled` state can continue.
Existing `succeeded` state refuses accidental rerun because the callable result
is not persisted. Delete/reset the state before rerunning.

Example:

```python
from pathlib import Path
from shared.ai import (
    RetryPolicy,
    default_managed_folder_ai_job_path,
    run_ai_job,
)

state_path = default_managed_folder_ai_job_path(
    Path("/path/to/folder"),
    "folder_analysis",
)

result = run_ai_job(
    job_name="folder_analysis",
    job_callable=lambda: perform_one_ai_request(),
    state_path=state_path,
    policy=RetryPolicy(
        interval_seconds=300,
        max_attempts=24,
        max_duration_seconds=7200,
    ),
)
```

Current integration status:
No existing pipeline is connected to this retry runner yet.
