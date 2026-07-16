"""Executable FOLDER_TO_INITIAL_INVENTORY pipeline."""

from __future__ import annotations

import argparse
from pathlib import Path

from actions.build_initial_folder_inventory import (
    build_initial_folder_inventory,
)


PIPELINE_ID = "FOLDER_TO_INITIAL_INVENTORY"


def run_folder_to_initial_inventory(
    target_folder: Path,
    *,
    refresh_folder_tree: bool = False,
) -> dict[str, object]:
    """Run initial inventory creation after preview approval."""
    return build_initial_folder_inventory(
        target_folder,
        refresh_folder_tree=refresh_folder_tree,
    )


def parse_arguments() -> argparse.Namespace:
    """Parse command-line arguments."""
    parser = argparse.ArgumentParser(
        description="Run FOLDER_TO_INITIAL_INVENTORY."
    )
    parser.add_argument(
        "target_folder",
        type=Path,
        help="Target folder to index.",
    )
    parser.add_argument(
        "--refresh-folder-tree",
        action="store_true",
        help="Explicitly rebuild _orsi/folder_tree.txt.",
    )
    return parser.parse_args()


def main() -> int:
    """Run the pipeline CLI."""
    arguments = parse_arguments()

    try:
        summary = run_folder_to_initial_inventory(
            arguments.target_folder,
            refresh_folder_tree=arguments.refresh_folder_tree,
        )
    except Exception as error:
        print(f"safe error: {error}")
        return 1

    print(f"pipeline: {PIPELINE_ID}")
    print(f"target folder: {summary['target_folder']}")
    print(f"inventory path: {summary['inventory_path']}")
    print(f"files indexed: {summary['files_indexed']}")
    print(f"folder tree exists: {summary['folder_tree_exists']}")
    print(f"folder tree refreshed: {summary['folder_tree_refreshed']}")
    print(f"PDF count: {summary['pdf_count']}")
    print("success: pipeline complete")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
