"""Register a managed folder from a human-owned request file."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from actions.initialize_folder_registration_request import (
    REQUEST_FILENAME,
)
from actions.register_managed_folder import register_managed_folder


REQUEST_SCHEMA_KEYS = {
    "schema_version",
    "approve_management",
    "folder_code",
    "display_name",
    "human_notes",
}


class FolderRegistrationRequestError(RuntimeError):
    """Raised for safe registration-request validation failures."""


def default_request_path(target_folder: Path) -> Path:
    """Return the default registration request path."""
    return target_folder.expanduser().resolve() / "_orsi" / REQUEST_FILENAME


def read_request_json(path: Path) -> dict[str, Any]:
    """Read a UTF-8 JSON request object."""
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError as error:
        raise FolderRegistrationRequestError(
            f"Registration request does not exist: {path}"
        ) from error
    except json.JSONDecodeError as error:
        raise FolderRegistrationRequestError(
            f"Registration request is not valid JSON: {path}"
        ) from error

    if not isinstance(value, dict):
        raise FolderRegistrationRequestError(
            "Registration request must be a JSON object."
        )

    return value


def validate_request(value: dict[str, Any]) -> dict[str, object]:
    """Validate registration request JSON and return normalized values."""
    if set(value.keys()) != REQUEST_SCHEMA_KEYS:
        raise FolderRegistrationRequestError(
            "Registration request contains unsupported fields."
        )

    if value["schema_version"] != "1.0":
        raise FolderRegistrationRequestError(
            "Unsupported registration request schema version."
        )

    approve_management = value["approve_management"]
    folder_code = value["folder_code"]
    display_name = value["display_name"]
    human_notes = value["human_notes"]

    if not isinstance(approve_management, bool):
        raise FolderRegistrationRequestError(
            "approve_management must be a JSON boolean."
        )

    if not isinstance(folder_code, str):
        raise FolderRegistrationRequestError(
            "folder_code must be a string."
        )

    if not isinstance(display_name, str):
        raise FolderRegistrationRequestError(
            "display_name must be a string."
        )

    if not isinstance(human_notes, str):
        raise FolderRegistrationRequestError(
            "human_notes must be a string."
        )

    normalized_code = folder_code.strip()
    normalized_display_name = display_name.strip()

    if approve_management and not normalized_code:
        raise FolderRegistrationRequestError(
            "folder_code must be provided before approval."
        )

    if approve_management and not normalized_display_name:
        raise FolderRegistrationRequestError(
            "display_name must be provided before approval."
        )

    return {
        "approve_management": approve_management,
        "folder_code": normalized_code,
        "display_name": normalized_display_name,
    }


def register_managed_folder_from_request(
    managed_repository_root: Path,
    target_folder: Path,
    *,
    request_path: Path | None = None,
) -> dict[str, object]:
    """Register a folder only after explicit human approval in JSON."""
    target = target_folder.expanduser().resolve()
    resolved_request_path = (
        request_path.expanduser().resolve()
        if request_path is not None
        else default_request_path(target)
    )
    request = validate_request(read_request_json(resolved_request_path))

    if not request["approve_management"]:
        return {
            "approved": False,
            "registered": False,
            "request_path": str(resolved_request_path),
            "target_folder": str(target),
            "message": "Folder management was not approved.",
        }

    summary = register_managed_folder(
        managed_repository_root,
        target,
        folder_code=str(request["folder_code"]),
        display_name=str(request["display_name"]),
    )
    summary.update({
        "request_path": str(resolved_request_path),
        "approved": True,
        "registered": True,
    })
    return summary
