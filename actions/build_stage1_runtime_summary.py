"""Build a safe Stage-1 runtime summary from persisted AI job state."""

from __future__ import annotations

import argparse
from datetime import UTC, datetime
import json
from pathlib import Path
from typing import Any


class Stage1RuntimeSummaryError(RuntimeError):
    """Raised when Stage-1 runtime state is malformed."""


def default_ai_job_state_path(target_folder: Path) -> Path:
    """Return the default folder-analysis AI job state path."""
    return (
        target_folder.expanduser().resolve()
        / "_orsi"
        / "ai_jobs"
        / "folder_analysis.json"
    )


def parse_time(value: Any, field_name: str) -> datetime | None:
    """Parse one optional persisted timestamp."""
    if value is None:
        return None

    if not isinstance(value, str) or not value.strip():
        raise Stage1RuntimeSummaryError(
            f"AI job state timestamp is invalid: {field_name}"
        )

    try:
        return datetime.fromisoformat(
            value.replace("Z", "+00:00")
        ).astimezone(UTC)
    except ValueError as error:
        raise Stage1RuntimeSummaryError(
            f"AI job state timestamp is invalid: {field_name}"
        ) from error


def format_runtime(seconds: float) -> str:
    """Return a compact human-readable runtime."""
    total_seconds = int(round(seconds))
    hours, remainder = divmod(total_seconds, 3600)
    minutes, final_seconds = divmod(remainder, 60)

    if hours:
        return f"{hours}h {minutes}m {final_seconds}s"

    if minutes:
        return f"{minutes}m {final_seconds}s"

    return f"{final_seconds}s"


def missing_state_summary() -> dict[str, object]:
    """Return a safe zero-attempt summary when no AI state exists."""
    return {
        "started_at": "",
        "completed_at": "",
        "runtime_seconds": 0,
        "runtime_human": "0s",
        "ai_attempt_count": 0,
        "ai_retry_count": 0,
        "ai_final_status": "not_available",
    }


def build_stage1_runtime_summary(
    target_folder: Path,
    *,
    ai_job_state_path: Path | None = None,
) -> dict[str, object]:
    """Build a safe Stage-1 runtime summary from folder_analysis AI state."""
    state_path = (
        ai_job_state_path.expanduser().resolve()
        if ai_job_state_path is not None
        else default_ai_job_state_path(target_folder)
    )

    if not state_path.exists():
        return missing_state_summary()

    try:
        state = json.loads(state_path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as error:
        raise Stage1RuntimeSummaryError(
            f"AI job state is malformed: {state_path}"
        ) from error

    if not isinstance(state, dict):
        raise Stage1RuntimeSummaryError(
            f"AI job state must contain an object: {state_path}"
        )

    attempt = state.get("attempt", 0)

    if not isinstance(attempt, int) or isinstance(attempt, bool) or attempt < 0:
        raise Stage1RuntimeSummaryError("AI job state attempt is invalid.")

    status = state.get("status", "unknown")

    if not isinstance(status, str) or not status.strip():
        raise Stage1RuntimeSummaryError("AI job state status is invalid.")

    started = parse_time(state.get("started_at"), "started_at")
    completed = parse_time(state.get("completed_at"), "completed_at")
    runtime_seconds = 0.0

    if started is not None and completed is not None:
        runtime_seconds = max(
            (completed - started).total_seconds(),
            0.0,
        )

    summary: dict[str, object] = {
        "started_at": state.get("started_at") if started is not None else "",
        "completed_at": (
            state.get("completed_at")
            if completed is not None
            else ""
        ),
        "runtime_seconds": round(runtime_seconds, 3),
        "runtime_human": format_runtime(runtime_seconds),
        "ai_attempt_count": attempt,
        "ai_retry_count": max(attempt - 1, 0),
        "ai_final_status": status,
    }
    last_error_category = state.get("last_error_category")

    if isinstance(last_error_category, str) and last_error_category.strip():
        summary["ai_last_error_category"] = last_error_category.strip()

    return summary


def parse_arguments() -> argparse.Namespace:
    """Parse command-line arguments."""
    parser = argparse.ArgumentParser(
        description="Build a safe Stage-1 runtime summary."
    )
    parser.add_argument(
        "target_folder",
        type=Path,
        help="Target folder containing _orsi/ai_jobs/folder_analysis.json.",
    )
    parser.add_argument(
        "--ai-job-state",
        type=Path,
        default=None,
        help="Optional explicit AI job state JSON path.",
    )
    return parser.parse_args()


def main() -> int:
    """Run the runtime summary CLI."""
    arguments = parse_arguments()

    try:
        summary = build_stage1_runtime_summary(
            arguments.target_folder,
            ai_job_state_path=arguments.ai_job_state,
        )
    except Exception as error:
        print(f"safe error: {error}")
        return 1

    print(json.dumps(summary, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
