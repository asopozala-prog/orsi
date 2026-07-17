"""In-memory Stage-1 progress runner for the Orsi backend."""

from __future__ import annotations

from copy import deepcopy
from pathlib import Path
from threading import Lock, Thread
from typing import Any

from orsi.backend.stage1_orchestrator import run_stage1
from orsi.backend.stage1_status_service import (
    artifact_paths,
    inspect_stage1_status,
    resolve_target_folder,
)


STAGE_MESSAGES = {
    1: "Looking around the folder…",
    2: "Making an inventory…",
    3: "Reading the PDF pages…",
    4: "Understanding the folder…",
    5: "Learning the document types…",
    6: "Updating the inventory…",
    7: "Finding document boundaries…",
    8: "Preparing separate documents…",
    9: "Writing the folder report…",
}

IDLE_STATE = {
    "status": "idle",
    "current_stage": 1,
    "stage_name": "",
    "stage_message": "",
    "completed_stages": [],
    "error": None,
    "result": None,
    "report_text": "",
}

_RUN_STATES: dict[str, dict[str, Any]] = {}
_RUN_LOCK = Lock()


def _safe_error(error: Exception) -> str:
    """Return a calm error string without traceback details."""
    text = str(error).strip()
    return text or "Stage 1 could not finish."


def _state_key(target_folder: Path) -> tuple[str, Path]:
    """Return the resolved folder key and path."""
    target = resolve_target_folder(target_folder)
    return str(target), target


def _read_report_text(target_folder: Path) -> str:
    """Read only the known Stage-1 folder report for the selected folder."""
    report_path = artifact_paths(target_folder)["folder_report"]

    if not report_path.exists() or not report_path.is_file():
        return ""

    return report_path.read_text(encoding="utf-8")


def _copy_state(state: dict[str, Any]) -> dict[str, Any]:
    """Return a defensive copy of one progress state."""
    return deepcopy(state)


def _completed_state(target: Path) -> dict[str, Any]:
    """Return a completed state for a folder whose artifacts are already done."""
    status = inspect_stage1_status(target)
    completed_stages = [
        stage["stage_number"]
        for stage in status.get("stages", [])
        if isinstance(stage, dict)
        and stage.get("status") == "complete"
    ]
    return {
        "status": "completed",
        "current_stage": 9,
        "stage_name": "FORMAT_STAGE1_FOLDER_REPORT",
        "stage_message": "Writing the folder report...",
        "completed_stages": completed_stages,
        "error": None,
        "result": None,
        "report_text": _read_report_text(target),
    }


def _run_worker(
    *,
    key: str,
    target: Path,
    resume_from_stage: int | None,
) -> None:
    """Run Stage 1 in a worker thread and update in-memory progress."""
    def progress_callback(event: dict[str, object]) -> None:
        stage_number = event.get("stage_number")
        pipeline_id = event.get("pipeline_id")
        status = event.get("status")

        if not isinstance(stage_number, int) or not isinstance(pipeline_id, str):
            return

        with _RUN_LOCK:
            state = _RUN_STATES.setdefault(key, deepcopy(IDLE_STATE))
            if status == "running":
                state["status"] = "running"
                state["current_stage"] = stage_number
                state["stage_name"] = pipeline_id
                state["stage_message"] = STAGE_MESSAGES.get(stage_number, "")
                return

            if status in {"succeeded", "skipped"}:
                completed = state.setdefault("completed_stages", [])
                if stage_number not in completed:
                    completed.append(stage_number)
                    completed.sort()
                return

            if status == "failed":
                state["status"] = "failed"
                state["current_stage"] = stage_number
                state["stage_name"] = pipeline_id
                state["stage_message"] = STAGE_MESSAGES.get(stage_number, "")

    try:
        result = run_stage1(
            target,
            resume_from_stage=resume_from_stage,
            progress_callback=progress_callback,
        )
        with _RUN_LOCK:
            state = _RUN_STATES.setdefault(key, deepcopy(IDLE_STATE))
            state["result"] = result
            if result.get("status") == "succeeded":
                state["status"] = "completed"
                state["current_stage"] = 9
                state["stage_name"] = "FORMAT_STAGE1_FOLDER_REPORT"
                state["stage_message"] = STAGE_MESSAGES[9]
                state["error"] = None
                state["report_text"] = _read_report_text(target)
            else:
                state["status"] = "failed"
                state["error"] = str(result.get("safe_error") or "Stage 1 failed.")
                state["report_text"] = ""
    except Exception as error:
        with _RUN_LOCK:
            state = _RUN_STATES.setdefault(key, deepcopy(IDLE_STATE))
            state["status"] = "failed"
            state["error"] = _safe_error(error)
            state["result"] = None
            state["report_text"] = ""


def start_stage1_run(
    target_folder: Path,
    *,
    resume_from_stage: int | None = None,
) -> dict[str, Any]:
    """Start Stage 1 in a worker thread or return an existing run state."""
    key, target = _state_key(target_folder)
    status = inspect_stage1_status(target)

    if status.get("next_stage") is None:
        completed = _completed_state(target)
        with _RUN_LOCK:
            _RUN_STATES[key] = completed
        return _copy_state(completed)

    with _RUN_LOCK:
        existing = _RUN_STATES.get(key)
        if existing and existing.get("status") == "running":
            return _copy_state(existing)

        initial = deepcopy(IDLE_STATE)
        initial["status"] = "running"
        initial["current_stage"] = resume_from_stage or status.get("next_stage") or 1
        initial["stage_name"] = ""
        initial["stage_message"] = STAGE_MESSAGES.get(
            int(initial["current_stage"]),
            "",
        )
        _RUN_STATES[key] = initial

    thread = Thread(
        target=_run_worker,
        kwargs={
            "key": key,
            "target": target,
            "resume_from_stage": resume_from_stage,
        },
        daemon=True,
    )
    thread.start()

    with _RUN_LOCK:
        return _copy_state(_RUN_STATES[key])


def inspect_stage1_progress(target_folder: Path) -> dict[str, Any]:
    """Return current in-memory progress for one selected folder."""
    key, target = _state_key(target_folder)

    with _RUN_LOCK:
        state = _RUN_STATES.get(key)
        if state is not None:
            return _copy_state(state)

    status = inspect_stage1_status(target)

    if status.get("next_stage") is None:
        return _completed_state(target)

    return deepcopy(IDLE_STATE)


def read_stage1_report_if_complete(target_folder: Path) -> str:
    """Return report text only when Stage 1 is complete for this folder."""
    target = resolve_target_folder(target_folder)
    status = inspect_stage1_status(target)

    if status.get("next_stage") is not None:
        return ""

    return _read_report_text(target)
