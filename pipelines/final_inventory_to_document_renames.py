"""Pipeline from final inventory to a safe document rename plan."""

from __future__ import annotations

import argparse
from pathlib import Path

from actions.apply_document_rename_plan import apply_document_rename_plan
from actions.build_document_rename_plan import build_document_rename_plan


def run_final_inventory_to_document_renames(
    target_folder: Path,
    *,
    apply_renames: bool = False,
) -> dict[str, object]:
    """Build a rename plan and optionally apply approved rename entries."""
    plan_result = build_document_rename_plan(target_folder)
    apply_result = apply_document_rename_plan(
        Path(str(plan_result["rename_plan_path"])),
        apply=apply_renames,
    )

    return {
        "target_folder": str(target_folder),
        "rename_plan_path": plan_result["rename_plan_path"],
        "plan": plan_result,
        "apply": apply_result,
    }


def main() -> None:
    """Run the pipeline from the command line."""
    parser = argparse.ArgumentParser(
        description="Build or apply a managed-folder document rename plan.",
    )
    parser.add_argument("target_folder", type=Path)
    parser.add_argument("--apply-renames", action="store_true")
    args = parser.parse_args()

    result = run_final_inventory_to_document_renames(
        args.target_folder,
        apply_renames=args.apply_renames,
    )
    plan = result["plan"]
    apply_result = result["apply"]
    assert isinstance(plan, dict)
    assert isinstance(apply_result, dict)
    print(f"rename plan written: {result['rename_plan_path']}")
    print(f"ready rename entries: {plan['ready']}")
    print(f"dry run: {not args.apply_renames}")
    print(f"renamed: {apply_result['renamed']}")


if __name__ == "__main__":
    main()
