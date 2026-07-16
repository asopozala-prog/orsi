"""Pipeline for merging issuer-layout candidates into layout knowledge."""

from __future__ import annotations

import argparse
from pathlib import Path

from actions.merge_issuer_layout_candidates import merge_issuer_layout_candidates


PIPELINE_ID = "ISSUER_LAYOUT_CANDIDATES_TO_LAYOUT_KNOWLEDGE"


def run_issuer_layout_candidates_to_layout_knowledge(
    target_folder: Path,
    candidate_path: Path,
    *,
    output_path: Path | None = None,
) -> dict[str, object]:
    """Merge a validated candidate JSON into permanent layout knowledge."""
    return merge_issuer_layout_candidates(
        target_folder,
        candidate_path,
        output_path=output_path,
    )


def parse_arguments() -> argparse.Namespace:
    """Parse command-line arguments."""
    parser = argparse.ArgumentParser(
        description="Merge issuer-layout candidates into managed-folder layout knowledge.",
    )
    parser.add_argument("target_folder", type=Path)
    parser.add_argument("candidate_path", type=Path)
    parser.add_argument("--output", type=Path, default=None)
    return parser.parse_args()


def main() -> int:
    """Run the pipeline from the command line with safe output."""
    args = parse_arguments()
    print(f"pipeline ID: {PIPELINE_ID}")
    print(f"target folder: {args.target_folder}")
    print(f"candidate path: {args.candidate_path}")

    try:
        result = run_issuer_layout_candidates_to_layout_knowledge(
            args.target_folder,
            args.candidate_path,
            output_path=args.output,
        )
    except Exception as error:
        print(f"safe error: {error}")
        return 1

    print(f"folder code: {result['folder_code']}")
    print(f"output path: {result['output_path']}")
    print(f"incoming layout count: {result['incoming_layout_count']}")
    print(f"created layout count: {result['created_layout_count']}")
    print(f"new version count: {result['new_version_count']}")
    print(f"unchanged layout count: {result['unchanged_layout_count']}")
    print(f"total layout count: {result['total_layout_count']}")
    print(f"output changed: {result['output_changed']}")
    print("success: issuer layout candidates merged")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
