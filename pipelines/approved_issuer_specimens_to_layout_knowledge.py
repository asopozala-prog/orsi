"""Pipeline from approved issuer specimens to permanent layout knowledge."""

from __future__ import annotations

import argparse
from pathlib import Path

from actions.analyze_issuer_layout_specimens import (
    analyze_issuer_layout_specimens,
    approved_issuer_entries,
    read_json_object,
)
from actions.merge_issuer_layout_candidates import merge_issuer_layout_candidates
from shared.ai.model_registry import get_model_config
from shared.ai.secrets import load_required_secret


PIPELINE_ID = "APPROVED_ISSUER_SPECIMENS_TO_LAYOUT_KNOWLEDGE"
TASK_GROUP = "issuer_layout_analysis"


def _default_paths(target_folder: Path) -> dict[str, Path]:
    target = target_folder.expanduser().resolve()
    orsi_folder = target / "_orsi"
    folder_knowledge = orsi_folder / "folder_knowledge"
    requests = orsi_folder / "requests"
    requests.mkdir(parents=True, exist_ok=True)
    return {
        "approved_specimens_path": (
            requests / "issuer_layout_specimens_approved.json"
        ),
        "candidate_schema_path": (
            folder_knowledge / "issuer_layout_schema_candidate.json"
        ),
        "report_output_path": (
            folder_knowledge / "issuer_layout_analysis_report.txt"
        ),
        "layout_knowledge_output_path": (
            folder_knowledge / "layout_knowledge.json"
        ),
    }


def run_approved_issuer_specimens_to_layout_knowledge(
    target_folder: Path,
    *,
    approved_specimens_path: Path | None = None,
    candidate_schema_path: Path | None = None,
    report_output_path: Path | None = None,
    layout_knowledge_output_path: Path | None = None,
) -> dict[str, object]:
    """Analyze approved specimens and merge validated layout knowledge."""
    target = target_folder.expanduser().resolve()
    defaults = _default_paths(target)
    approved_path = (
        approved_specimens_path.expanduser().resolve()
        if approved_specimens_path is not None
        else defaults["approved_specimens_path"]
    )
    candidate_path = (
        candidate_schema_path.expanduser().resolve()
        if candidate_schema_path is not None
        else defaults["candidate_schema_path"]
    )
    report_path = (
        report_output_path.expanduser().resolve()
        if report_output_path is not None
        else defaults["report_output_path"]
    )
    layout_output = (
        layout_knowledge_output_path.expanduser().resolve()
        if layout_knowledge_output_path is not None
        else defaults["layout_knowledge_output_path"]
    )

    if not approved_path.exists():
        raise FileNotFoundError(
            f"Approved issuer specimen file is missing: {approved_path}"
        )

    model_config = get_model_config(TASK_GROUP)
    api_key_present = bool(load_required_secret(model_config.api_key_env_var))
    approved_input = read_json_object(approved_path)
    approved_count = len(approved_issuer_entries(approved_input))

    analysis_summary = analyze_issuer_layout_specimens(
        approved_path,
        report_output=report_path,
        json_output=candidate_path,
    )
    merge_summary = merge_issuer_layout_candidates(
        target,
        candidate_path,
        output_path=layout_output,
    )

    return {
        "pipeline_id": PIPELINE_ID,
        "target_folder": str(target),
        "approved_issuer_count": approved_count,
        "model_name": model_config.model_name,
        "api_key_present": api_key_present,
        "candidate_schema_path": str(candidate_path),
        "report_path": str(report_path),
        "layout_knowledge_output_path": str(layout_output),
        "analysis": analysis_summary,
        "merge": merge_summary,
    }


def parse_arguments() -> argparse.Namespace:
    """Parse command-line arguments."""
    parser = argparse.ArgumentParser(
        description="Analyze approved issuer specimens and merge layout knowledge.",
    )
    parser.add_argument("target_folder", type=Path)
    parser.add_argument("--approved-specimens", type=Path, default=None)
    parser.add_argument("--candidate-schema", type=Path, default=None)
    parser.add_argument("--report-output", type=Path, default=None)
    parser.add_argument("--layout-knowledge-output", type=Path, default=None)
    return parser.parse_args()


def main() -> int:
    """Run the pipeline CLI with safe output."""
    args = parse_arguments()
    print(f"pipeline ID: {PIPELINE_ID}")
    print(f"target folder: {args.target_folder}")

    try:
        result = run_approved_issuer_specimens_to_layout_knowledge(
            args.target_folder,
            approved_specimens_path=args.approved_specimens,
            candidate_schema_path=args.candidate_schema,
            report_output_path=args.report_output,
            layout_knowledge_output_path=args.layout_knowledge_output,
        )
    except Exception as error:
        print(f"safe error: {error}")
        return 1

    merge = result["merge"]
    assert isinstance(merge, dict)
    print(f"approved issuer count: {result['approved_issuer_count']}")
    print(f"model name: {result['model_name']}")
    print(f"API key present: {result['api_key_present']}")
    print(f"candidate schema path: {result['candidate_schema_path']}")
    print(f"report path: {result['report_path']}")
    print(
        "permanent layout knowledge path: "
        f"{result['layout_knowledge_output_path']}"
    )
    print(f"created layout count: {merge['created_layout_count']}")
    print(f"new version count: {merge['new_version_count']}")
    print(f"unchanged layout count: {merge['unchanged_layout_count']}")
    print("success: approved issuer specimens merged")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
