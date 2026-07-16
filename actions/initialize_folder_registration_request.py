"""Create a human-owned managed-folder registration request template."""

from __future__ import annotations

import json
from pathlib import Path


REQUEST_FILENAME = "folder_registration_request.json"
REQUEST_TEMPLATE: dict[str, object] = {
    "schema_version": "1.0",
    "approve_management": False,
    "folder_code": "",
    "display_name": "",
    "human_notes": "",
}


class FolderRegistrationRequestInitializationError(RuntimeError):
    """Raised for safe request-template initialization failures."""


def validate_target_folder(target_folder: Path) -> Path:
    """Return a resolved target folder that can hold a request template."""
    target = target_folder.expanduser().resolve()

    if not target.exists():
        raise FileNotFoundError(
            f"Target folder does not exist: {target}"
        )

    if not target.is_dir():
        raise NotADirectoryError(
            f"Target folder is not a directory: {target}"
        )

    if target.name.startswith("_"):
        raise FolderRegistrationRequestInitializationError(
            "Target folder must not be underscore-prefixed."
        )

    return target


def default_request_path(target_folder: Path) -> Path:
    """Return the default human registration request path."""
    return target_folder.expanduser().resolve() / "_orsi" / REQUEST_FILENAME


def initialize_folder_registration_request(
    target_folder: Path,
) -> dict[str, object]:
    """Create a human-editable registration request only when missing."""
    target = validate_target_folder(target_folder)
    request_path = default_request_path(target)
    request_path.parent.mkdir(exist_ok=True)

    request_created = not request_path.exists()

    if request_created:
        request_path.write_text(
            json.dumps(REQUEST_TEMPLATE, ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
        )

    return {
        "target_folder": str(target),
        "request_path": str(request_path),
        "request_created": request_created,
    }
