"""Executable FOLDER_REGISTRATION_REQUEST_TO_MANAGED_FOLDER pipeline."""

from __future__ import annotations

import argparse
from pathlib import Path

from actions.initialize_folder_registration_request import (
    default_request_path,
    initialize_folder_registration_request,
)
from actions.register_managed_folder_from_request import (
    register_managed_folder_from_request,
)


PIPELINE_ID = "FOLDER_REGISTRATION_REQUEST_TO_MANAGED_FOLDER"


def run_folder_registration_request_to_managed_folder(
    managed_repository_root: Path,
    target_folder: Path,
    *,
    request_path: Path | None = None,
    initialize_request_if_missing: bool = True,
) -> dict[str, object]:
    """Run request-file controlled managed-folder registration."""
    target = target_folder.expanduser().resolve()
    resolved_request_path = (
        request_path.expanduser().resolve()
        if request_path is not None
        else default_request_path(target)
    )

    if not resolved_request_path.exists() and initialize_request_if_missing:
        request_summary = initialize_folder_registration_request(target)
        return {
            "pipeline_id": PIPELINE_ID,
            "target_folder": request_summary["target_folder"],
            "request_path": request_summary["request_path"],
            "request_created": request_summary["request_created"],
            "human_input_required": True,
            "registered": False,
        }

    result = register_managed_folder_from_request(
        managed_repository_root,
        target,
        request_path=resolved_request_path,
    )
    result.update({
        "pipeline_id": PIPELINE_ID,
        "request_created": False,
        "human_input_required": False,
    })
    return result


def parse_arguments() -> argparse.Namespace:
    """Parse command-line arguments."""
    parser = argparse.ArgumentParser(
        description="Run FOLDER_REGISTRATION_REQUEST_TO_MANAGED_FOLDER."
    )
    parser.add_argument(
        "managed_repository_root",
        type=Path,
        help="Managed repository root.",
    )
    parser.add_argument(
        "target_folder",
        type=Path,
        help="Target folder containing or receiving a request file.",
    )
    parser.add_argument(
        "--request",
        type=Path,
        default=None,
        help="Optional registration request path.",
    )
    parser.add_argument(
        "--no-initialize-request",
        action="store_true",
        help="Fail instead of creating a missing request template.",
    )
    return parser.parse_args()


def main() -> int:
    """Run the pipeline CLI."""
    arguments = parse_arguments()

    try:
        summary = run_folder_registration_request_to_managed_folder(
            arguments.managed_repository_root,
            arguments.target_folder,
            request_path=arguments.request,
            initialize_request_if_missing=not arguments.no_initialize_request,
        )
    except Exception as error:
        print(f"safe error: {error}")
        return 1

    print(f"pipeline: {PIPELINE_ID}")
    print(f"managed repository root: {arguments.managed_repository_root.expanduser().resolve()}")
    print(f"target folder: {summary['target_folder']}")
    print(f"request path: {summary['request_path']}")
    print(f"request created: {summary.get('request_created', False)}")
    print(f"human input required: {summary.get('human_input_required', False)}")
    print(f"approval granted: {summary.get('approved', False)}")
    print(f"registered: {summary.get('registered', False)}")

    if summary.get("registered"):
        print(f"folder code: {summary['folder_code']}")
        print(f"folder identity path: {summary['folder_identity_path']}")
        print(f"registry path: {summary['registry_path']}")
        print("success: pipeline complete")
    elif summary.get("human_input_required"):
        print("waiting-for-human-input")
    else:
        print("no-op: folder management was not approved")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
