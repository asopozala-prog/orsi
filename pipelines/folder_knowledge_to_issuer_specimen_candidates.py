"""Pipeline from folder knowledge to issuer specimen candidate JSON."""

from __future__ import annotations

import argparse
from pathlib import Path

from actions.select_issuer_layout_specimens import select_issuer_layout_specimens


PIPELINE_ID = "FOLDER_KNOWLEDGE_TO_ISSUER_SPECIMEN_CANDIDATES"


def run_folder_knowledge_to_issuer_specimen_candidates(
    target_folder: Path,
    *,
    output_path: Path | None = None,
) -> dict[str, object]:
    """Create issuer-layout specimen candidates for human approval."""
    target = target_folder.expanduser().resolve()
    orsi_folder = target / "_orsi"
    folder_knowledge = orsi_folder / "folder_knowledge"
    requests_folder = orsi_folder / "requests"
    requests_folder.mkdir(parents=True, exist_ok=True)

    output = (
        output_path.expanduser().resolve()
        if output_path is not None
        else folder_knowledge / "issuer_layout_specimen_candidates.json"
    )
    result = select_issuer_layout_specimens(
        target,
        folder_knowledge / "folder_analysis_result.json",
        orsi_folder / "inventory.csv",
        output,
    )
    issuers = result.get("issuers", [])
    issuer_count = len(issuers) if isinstance(issuers, list) else 0
    issuers_with_candidates = sum(
        1
        for issuer in issuers
        if isinstance(issuer, dict)
        and isinstance(issuer.get("candidate_files"), list)
        and len(issuer["candidate_files"]) > 0
    )

    return {
        "target_folder": str(target),
        "issuer_count": issuer_count,
        "issuers_with_candidates": issuers_with_candidates,
        "issuers_without_candidates": issuer_count - issuers_with_candidates,
        "output_path": str(output),
        "approval_request_folder": str(requests_folder),
    }


def parse_arguments() -> argparse.Namespace:
    """Parse command-line arguments."""
    parser = argparse.ArgumentParser(
        description="Create issuer-layout specimen candidates for human approval.",
    )
    parser.add_argument("target_folder", type=Path)
    parser.add_argument("--output", type=Path, default=None)
    return parser.parse_args()


def main() -> int:
    """Run the pipeline CLI with safe output."""
    args = parse_arguments()
    print(f"pipeline ID: {PIPELINE_ID}")
    print(f"target folder: {args.target_folder}")

    try:
        result = run_folder_knowledge_to_issuer_specimen_candidates(
            args.target_folder,
            output_path=args.output,
        )
    except Exception as error:
        print(f"safe error: {error}")
        return 1

    print(f"issuer count: {result['issuer_count']}")
    print(f"issuers with candidates: {result['issuers_with_candidates']}")
    print(f"issuers without candidates: {result['issuers_without_candidates']}")
    print(f"output path: {result['output_path']}")
    print("success: issuer specimen candidates created")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
