"""Backend Stage-1 orchestrator built from permanent pipeline entry points."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
import time

from actions.format_folder_analysis_report import format_folder_analysis_report
from pipelines.document_boundaries_to_split_documents import (
    PIPELINE_ID as SPLIT_DOCUMENTS_PIPELINE_ID,
    run_document_boundaries_to_split_documents,
)
from pipelines.folder_analysis_to_document_boundaries import (
    PIPELINE_ID as BOUNDARY_PIPELINE_ID,
    run_folder_analysis_to_document_boundaries,
)
from pipelines.folder_issuers_to_document_taxonomy import (
    PIPELINE_ID as TAXONOMY_PIPELINE_ID,
    run_folder_issuers_to_document_taxonomy,
)
from pipelines.folder_knowledge_to_enriched_inventory import (
    PIPELINE_ID as ENRICHED_INVENTORY_PIPELINE_ID,
    run_folder_knowledge_to_enriched_inventory,
)
from pipelines.folder_to_initial_inventory import (
    PIPELINE_ID as INVENTORY_PIPELINE_ID,
    run_folder_to_initial_inventory,
)
from pipelines.folder_to_inspection_preview import (
    PIPELINE_ID as PREVIEW_PIPELINE_ID,
    run_folder_to_inspection_preview,
)
from pipelines.page_evidence_to_folder_knowledge import (
    PIPELINE_ID as KNOWLEDGE_PIPELINE_ID,
    run_page_evidence_to_folder_knowledge,
)
from pipelines.pdf_folder_to_page_evidence import (
    PIPELINE_ID as EVIDENCE_PIPELINE_ID,
    run_pdf_folder_to_page_evidence,
)
from shared.ai import default_managed_folder_ai_job_path

from orsi.backend.stage1_status_service import (
    STAGE_DEFINITIONS,
    artifact_paths,
    inspect_stage1_status,
    resolve_target_folder,
)


@dataclass(frozen=True)
class StageRunner:
    """One executable Stage-1 backend stage."""

    stage_number: int
    pipeline_id: str
    runner: Callable[[Path], dict[str, object]]
    output_artifact_names: tuple[str, ...]


StageProgressCallback = Callable[[dict[str, object]], None]


def utc_now_iso() -> str:
    """Return a UTC ISO-8601 timestamp."""
    return datetime.now(UTC).isoformat().replace("+00:00", "Z")


def format_final_report(target_folder: Path) -> dict[str, object]:
    """Regenerate the final Stage-1 human report."""
    return format_folder_analysis_report(target_folder)


def stage_runners() -> list[StageRunner]:
    """Return the permanent Stage-1 backend pipeline order."""
    return [
        StageRunner(1, PREVIEW_PIPELINE_ID, run_folder_to_inspection_preview, ("folder_tree",)),
        StageRunner(2, INVENTORY_PIPELINE_ID, run_folder_to_initial_inventory, ("inventory",)),
        StageRunner(3, EVIDENCE_PIPELINE_ID, run_pdf_folder_to_page_evidence, ("pdf_page_evidence",)),
        StageRunner(4, KNOWLEDGE_PIPELINE_ID, run_page_evidence_to_folder_knowledge, ("folder_analysis_result",)),
        StageRunner(5, TAXONOMY_PIPELINE_ID, run_folder_issuers_to_document_taxonomy, ("issuer_document_taxonomy",)),
        StageRunner(6, ENRICHED_INVENTORY_PIPELINE_ID, run_folder_knowledge_to_enriched_inventory, ("inventory", "folder_report")),
        StageRunner(7, BOUNDARY_PIPELINE_ID, run_folder_analysis_to_document_boundaries, ("document_boundaries",)),
        StageRunner(8, SPLIT_DOCUMENTS_PIPELINE_ID, run_document_boundaries_to_split_documents, ("split_inventory",)),
        StageRunner(9, "FORMAT_STAGE1_FOLDER_REPORT", format_final_report, ("folder_report",)),
    ]


def emit_stage_progress(
    progress_callback: StageProgressCallback | None,
    *,
    stage_number: int,
    pipeline_id: str,
    status: str,
) -> None:
    """Emit one safe progress event for a stage transition."""
    if progress_callback is None:
        return

    progress_callback(
        {
            "stage_number": stage_number,
            "pipeline_id": pipeline_id,
            "status": status,
        }
    )


def safe_output_paths(
    *,
    target: Path,
    artifact_names: tuple[str, ...],
) -> list[str]:
    """Return known safe output paths for one stage."""
    paths = artifact_paths(target)
    return [
        str(paths[name])
        for name in artifact_names
        if name in paths
    ]


def failed_result(
    *,
    target: Path,
    started_at: str,
    start_time: float,
    stages: list[dict[str, object]],
    error: Exception,
) -> dict[str, object]:
    """Build a safe failed orchestrator result."""
    completed_at = utc_now_iso()
    paths = artifact_paths(target)
    return {
        "target_folder": str(target),
        "status": "failed",
        "started_at": started_at,
        "completed_at": completed_at,
        "runtime_seconds": round(time.monotonic() - start_time, 3),
        "stages": stages,
        "inventory_path": str(paths["inventory"]),
        "folder_report_path": str(paths["folder_report"]),
        "folder_analysis_job_state_path": str(
            default_managed_folder_ai_job_path(target, "folder_analysis")
        ),
        "issuer_taxonomy_job_state_path": str(
            default_managed_folder_ai_job_path(target, "issuer_document_taxonomy")
        ),
        "safe_error": str(error),
    }


def succeeded_result(
    *,
    target: Path,
    started_at: str,
    start_time: float,
    stages: list[dict[str, object]],
) -> dict[str, object]:
    """Build a safe successful orchestrator result."""
    completed_at = utc_now_iso()
    paths = artifact_paths(target)
    return {
        "target_folder": str(target),
        "status": "succeeded",
        "started_at": started_at,
        "completed_at": completed_at,
        "runtime_seconds": round(time.monotonic() - start_time, 3),
        "stages": stages,
        "inventory_path": str(paths["inventory"]),
        "folder_report_path": str(paths["folder_report"]),
        "folder_analysis_job_state_path": str(
            default_managed_folder_ai_job_path(target, "folder_analysis")
        ),
        "issuer_taxonomy_job_state_path": str(
            default_managed_folder_ai_job_path(target, "issuer_document_taxonomy")
        ),
        "safe_error": "",
    }


def earliest_incomplete_stage(target: Path) -> int | None:
    """Return the first incomplete stage number, or None when complete."""
    status = inspect_stage1_status(target)
    next_stage = status.get("next_stage")
    if next_stage is None:
        return None
    if not isinstance(next_stage, int):
        raise ValueError("Stage-1 status returned an invalid next_stage.")
    return next_stage


def verify_resume_prerequisites(
    *,
    target: Path,
    resume_from_stage: int,
) -> None:
    """Require all earlier stages to be complete before explicit resume."""
    status = inspect_stage1_status(target)
    stages = status.get("stages", [])

    if not isinstance(stages, list):
        raise ValueError("Stage-1 status returned invalid stage entries.")

    for entry in stages:
        if not isinstance(entry, dict):
            continue

        stage_number = entry.get("stage_number")

        if (
            isinstance(stage_number, int)
            and stage_number < resume_from_stage
            and entry.get("status") != "complete"
        ):
            raise RuntimeError(
                "Cannot resume from stage "
                f"{resume_from_stage}; stage {stage_number} is incomplete."
            )


def run_stage1(
    target_folder: Path,
    *,
    resume_from_stage: int | None = None,
    progress_callback: StageProgressCallback | None = None,
) -> dict[str, object]:
    """Run the Stage-1 backend workflow using permanent pipelines only."""
    started_at = utc_now_iso()
    start_time = time.monotonic()
    target = resolve_target_folder(target_folder)
    runners = stage_runners()
    stages: list[dict[str, object]] = []

    if resume_from_stage is not None and resume_from_stage not in range(1, 10):
        return failed_result(
            target=target,
            started_at=started_at,
            start_time=start_time,
            stages=stages,
            error=ValueError("resume_from_stage must be between 1 and 9."),
        )

    try:
        if resume_from_stage is None:
            start_stage = earliest_incomplete_stage(target)
            if start_stage is None:
                for runner in runners:
                    stages.append(
                        {
                            "stage_number": runner.stage_number,
                            "pipeline_id": runner.pipeline_id,
                            "status": "skipped",
                            "output_paths": safe_output_paths(
                                target=target,
                                artifact_names=runner.output_artifact_names,
                            ),
                        }
                    )
                return succeeded_result(
                    target=target,
                    started_at=started_at,
                    start_time=start_time,
                    stages=stages,
                )
        else:
            start_stage = resume_from_stage
            verify_resume_prerequisites(
                target=target,
                resume_from_stage=start_stage,
            )

        for runner in runners:
            if runner.stage_number < start_stage:
                emit_stage_progress(
                    progress_callback,
                    stage_number=runner.stage_number,
                    pipeline_id=runner.pipeline_id,
                    status="skipped",
                )
                stages.append(
                    {
                        "stage_number": runner.stage_number,
                        "pipeline_id": runner.pipeline_id,
                        "status": "skipped",
                        "output_paths": safe_output_paths(
                            target=target,
                            artifact_names=runner.output_artifact_names,
                        ),
                    }
                )
                continue

            try:
                emit_stage_progress(
                    progress_callback,
                    stage_number=runner.stage_number,
                    pipeline_id=runner.pipeline_id,
                    status="running",
                )
                runner.runner(target)
            except Exception as error:
                emit_stage_progress(
                    progress_callback,
                    stage_number=runner.stage_number,
                    pipeline_id=runner.pipeline_id,
                    status="failed",
                )
                stages.append(
                    {
                        "stage_number": runner.stage_number,
                        "pipeline_id": runner.pipeline_id,
                        "status": "failed",
                        "output_paths": safe_output_paths(
                            target=target,
                            artifact_names=runner.output_artifact_names,
                        ),
                    }
                )
                return failed_result(
                    target=target,
                    started_at=started_at,
                    start_time=start_time,
                    stages=stages,
                    error=error,
                )

            emit_stage_progress(
                progress_callback,
                stage_number=runner.stage_number,
                pipeline_id=runner.pipeline_id,
                status="succeeded",
            )
            stages.append(
                {
                    "stage_number": runner.stage_number,
                    "pipeline_id": runner.pipeline_id,
                    "status": "succeeded",
                    "output_paths": safe_output_paths(
                        target=target,
                        artifact_names=runner.output_artifact_names,
                    ),
                }
            )

    except Exception as error:
        return failed_result(
            target=target,
            started_at=started_at,
            start_time=start_time,
            stages=stages,
            error=error,
        )

    return succeeded_result(
        target=target,
        started_at=started_at,
        start_time=start_time,
        stages=stages,
    )


def pipeline_order() -> list[str]:
    """Return the Stage-1 pipeline IDs in execution order."""
    return [
        definition.pipeline_id
        for definition in STAGE_DEFINITIONS
    ]
