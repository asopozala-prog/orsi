"""Pipeline from managed-folder observations to final inventory CSV."""

from __future__ import annotations

import argparse
from pathlib import Path

from actions.build_final_inventory import build_final_inventory


def run_managed_folder_to_final_inventory(
    target_folder: Path,
) -> dict[str, object]:
    """Build the final inventory for one managed folder."""
    return build_final_inventory(target_folder)


def main() -> None:
    """Run the pipeline from the command line."""
    parser = argparse.ArgumentParser(
        description="Build a final logical-document inventory for a managed folder.",
    )
    parser.add_argument("target_folder", type=Path)
    args = parser.parse_args()

    result = run_managed_folder_to_final_inventory(args.target_folder)
    print(f"inventory written: {result['inventory_path']}")
    print(f"rows written: {result['rows_written']}")
    print(f"logical rows created: {result['logical_rows_created']}")
    print(f"changed: {result['changed']}")


if __name__ == "__main__":
    main()
