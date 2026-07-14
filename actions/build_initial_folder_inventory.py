"""Build the initial Orsi inventory after folder preview approval."""

from __future__ import annotations

import argparse
from pathlib import Path
from typing import Any

from actions.build_inventory import build_inventory
from actions.folder_tree_builder import build_folder_tree
from actions.inspect_folder_preview import (
    ORSI_FOLDER_NAME,
    collect_folder_items,
    count_file_types,
    inspect_pdf_workload,
    validate_folder,
)


def build_initial_folder_inventory(
    target_folder: Path,
    *,
    refresh_folder_tree: bool = False,
) -> dict[str, Any]:
    """Build inventory without refreshing folder tree unless requested."""
    target_folder = validate_folder(target_folder)

    orsi_dir = target_folder / ORSI_FOLDER_NAME
    inventory_path = orsi_dir / "inventory.csv"
    folder_tree_path = orsi_dir / "folder_tree.txt"

    orsi_dir.mkdir(exist_ok=True)

    indexed_count = build_inventory(
        shelf_root=target_folder,
        inventory_path=inventory_path,
        parsers=[],
        category_code="FILE",
    )

    if refresh_folder_tree:
        build_folder_tree(
            shelf_root=target_folder,
            output_path=folder_tree_path,
        )

    files, folders = collect_folder_items(target_folder)
    pdf_workload = inspect_pdf_workload(files)

    return {
        "target_folder": str(target_folder),
        "files_indexed": indexed_count,
        "folders_found": len(folders),
        "file_types": count_file_types(files),
        "inventory_path": str(inventory_path),
        "folder_tree_path": str(folder_tree_path),
        "folder_tree_exists": folder_tree_path.exists(),
        "folder_tree_refreshed": refresh_folder_tree,
        **pdf_workload,
    }


def parse_arguments() -> argparse.Namespace:
    """Parse command-line arguments."""
    parser = argparse.ArgumentParser(
        description="Build _orsi/inventory.csv after preview approval."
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
    """Run the initial inventory CLI."""
    arguments = parse_arguments()

    try:
        summary = build_initial_folder_inventory(
            arguments.target_folder,
            refresh_folder_tree=arguments.refresh_folder_tree,
        )
    except Exception as error:
        print(f"safe error: {error}")
        return 1

    print(f"target folder: {summary['target_folder']}")
    print(f"inventory: {summary['inventory_path']}")
    print(f"folder tree: {summary['folder_tree_path']}")
    print(f"folder tree exists: {summary['folder_tree_exists']}")
    print(f"folder tree refreshed: {summary['folder_tree_refreshed']}")
    print(f"files indexed: {summary['files_indexed']}")
    print(f"folders found: {summary['folders_found']}")
    print(f"PDF count: {summary['pdf_count']}")
    print(f"total PDF pages: {summary['total_pdf_pages']}")
    print(f"unreadable PDF count: {summary['unreadable_pdf_count']}")
    print(
        "boundary candidate count: "
        f"{summary['boundary_candidate_count']}"
    )
    print("success: initial folder inventory complete")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
