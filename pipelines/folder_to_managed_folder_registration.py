"""Executable FOLDER_TO_MANAGED_FOLDER_REGISTRATION pipeline."""

from __future__ import annotations

import argparse
from pathlib import Path

from actions.register_managed_folder import register_managed_folder


PIPELINE_ID = "FOLDER_TO_MANAGED_FOLDER_REGISTRATION"


def run_folder_to_managed_folder_registration(
    managed_repository_root: Path,
    target_folder: Path,
    *,
    folder_code: str,
    display_name: str,
) -> dict[str, object]:
    """Register a human-approved folder with Orsi Brain."""
    return register_managed_folder(
        managed_repository_root,
        target_folder,
        folder_code=folder_code,
        display_name=display_name,
    )


def parse_arguments() -> argparse.Namespace:
    """Parse command-line arguments."""
    parser = argparse.ArgumentParser(
        description="Run FOLDER_TO_MANAGED_FOLDER_REGISTRATION."
    )
    parser.add_argument(
        "managed_repository_root",
        type=Path,
        help="Managed repository root.",
    )
    parser.add_argument(
        "target_folder",
        type=Path,
        help="Human-approved target folder to register.",
    )
    parser.add_argument(
        "--folder-code",
        required=True,
        help="2-4 letter uppercase folder namespace.",
    )
    parser.add_argument(
        "--display-name",
        required=True,
        help="Human-readable display name.",
    )
    return parser.parse_args()


def main() -> int:
    """Run the pipeline CLI."""
    arguments = parse_arguments()

    try:
        summary = run_folder_to_managed_folder_registration(
            arguments.managed_repository_root,
            arguments.target_folder,
            folder_code=arguments.folder_code,
            display_name=arguments.display_name,
        )
    except Exception as error:
        print(f"safe error: {error}")
        return 1

    print(f"pipeline: {PIPELINE_ID}")
    print(f"brain root: {arguments.managed_repository_root.expanduser().resolve()}")
    print(f"folder code: {summary['folder_code']}")
    print(f"display name: {summary['display_name']}")
    print(f"target folder: {summary['current_path']}")
    print(f"folder identity path: {summary['folder_identity_path']}")
    print(f"registry path: {summary['registry_path']}")
    print(f"registration created: {summary['registration_created']}")
    print(f"registry row created: {summary['registry_row_created']}")
    print("success: pipeline complete")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
