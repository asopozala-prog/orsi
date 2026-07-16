"""Initialize the central Orsi Brain registry and knowledge structure."""

from __future__ import annotations

import csv
import json
from datetime import UTC, datetime
from pathlib import Path
from typing import Any
from uuid import uuid4


BRAIN_IDENTITY_FILENAME = "brain_identity.json"
MANAGED_FOLDERS_FILENAME = "managed_folders.csv"
MANAGED_FOLDERS_HEADER = [
    "folder_code",
    "folder_uuid",
    "display_name",
    "current_path",
    "status",
    "registered_at",
    "last_verified_at",
    "knowledge_path",
    "layout_namespace",
]


class OrsiBrainInitializationError(RuntimeError):
    """Raised for safe Orsi Brain initialization failures."""


def utc_now_iso() -> str:
    """Return a UTC ISO-8601 timestamp."""
    return datetime.now(UTC).isoformat().replace("+00:00", "Z")


def validate_managed_repository_root(path: Path) -> Path:
    """Return a resolved existing managed repository root."""
    root = path.expanduser().resolve()

    if not root.exists():
        raise FileNotFoundError(
            f"Managed repository root does not exist: {root}"
        )

    if not root.is_dir():
        raise NotADirectoryError(
            f"Managed repository root is not a directory: {root}"
        )

    return root


def validate_brain_folder_name(brain_folder_name: str) -> str:
    """Validate a simple brain folder name."""
    if not brain_folder_name:
        raise OrsiBrainInitializationError(
            "Brain folder name must not be empty."
        )

    if brain_folder_name in {".", ".."}:
        raise OrsiBrainInitializationError(
            "Brain folder name must be a simple folder name."
        )

    if Path(brain_folder_name).name != brain_folder_name:
        raise OrsiBrainInitializationError(
            "Brain folder name must not contain path separators."
        )

    if "/" in brain_folder_name or "\\" in brain_folder_name:
        raise OrsiBrainInitializationError(
            "Brain folder name must not contain path separators."
        )

    return brain_folder_name


def read_json_object(path: Path) -> dict[str, Any]:
    """Read a UTF-8 JSON object."""
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as error:
        raise OrsiBrainInitializationError(
            f"Brain identity JSON is malformed: {path}"
        ) from error

    if not isinstance(value, dict):
        raise OrsiBrainInitializationError(
            f"Brain identity JSON must be an object: {path}"
        )

    return value


def validate_brain_identity(
    identity: dict[str, Any],
    *,
    managed_repository_root: Path,
) -> None:
    """Validate an existing brain identity file."""
    required_strings = [
        "schema_version",
        "brain_uuid",
        "brain_name",
        "managed_repository_root",
        "created_at",
        "status",
    ]

    for field_name in required_strings:
        if not isinstance(identity.get(field_name), str):
            raise OrsiBrainInitializationError(
                f"Brain identity field is missing or invalid: {field_name}"
            )

    if identity["schema_version"] != "1.0":
        raise OrsiBrainInitializationError(
            "Unsupported brain identity schema version."
        )

    recorded_root = Path(
        identity["managed_repository_root"]
    ).expanduser().resolve()

    if recorded_root != managed_repository_root:
        raise OrsiBrainInitializationError(
            "Existing Orsi Brain belongs to another repository root."
        )


def create_brain_identity(managed_repository_root: Path) -> dict[str, str]:
    """Create a new brain identity object."""
    return {
        "schema_version": "1.0",
        "brain_uuid": str(uuid4()),
        "brain_name": "Orsi Brain",
        "managed_repository_root": str(managed_repository_root),
        "created_at": utc_now_iso(),
        "status": "active",
    }


def initialize_orsi_brain(
    managed_repository_root: Path,
    *,
    brain_folder_name: str = "orsi_brain",
) -> dict[str, object]:
    """Initialize Orsi Brain storage and permanent knowledge folders."""
    root = validate_managed_repository_root(managed_repository_root)
    brain_name = validate_brain_folder_name(brain_folder_name)
    brain_folder = root / brain_name
    incoming_path = brain_folder / "incoming"
    logs_path = brain_folder / "logs"
    config_path = brain_folder / "config"
    knowledge_path = brain_folder / "knowledge"
    document_library_path = knowledge_path / "document_library"
    issuer_layouts_path = knowledge_path / "issuer_layouts"
    folder_layouts_path = knowledge_path / "folder_layouts"
    cache_path = brain_folder / "cache"
    brain_identity_path = brain_folder / BRAIN_IDENTITY_FILENAME
    registry_path = brain_folder / MANAGED_FOLDERS_FILENAME

    brain_existed = brain_folder.exists()
    brain_folder.mkdir(exist_ok=True)
    incoming_path.mkdir(exist_ok=True)
    logs_path.mkdir(exist_ok=True)
    config_path.mkdir(exist_ok=True)
    knowledge_path.mkdir(exist_ok=True)
    document_library_path.mkdir(exist_ok=True)
    issuer_layouts_path.mkdir(exist_ok=True)
    folder_layouts_path.mkdir(exist_ok=True)
    cache_path.mkdir(exist_ok=True)

    brain_created = not brain_existed

    if brain_identity_path.exists():
        identity = read_json_object(brain_identity_path)
        validate_brain_identity(
            identity,
            managed_repository_root=root,
        )
        brain_identity_created = False
    else:
        identity = create_brain_identity(root)
        brain_identity_path.write_text(
            json.dumps(identity, ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
        )
        brain_identity_created = True

    if registry_path.exists():
        registry_created = False
    else:
        with registry_path.open("w", newline="", encoding="utf-8") as output:
            writer = csv.writer(output)
            writer.writerow(MANAGED_FOLDERS_HEADER)
        registry_created = True

    return {
        "managed_repository_root": str(root),
        "brain_folder": str(brain_folder),
        "brain_identity_path": str(brain_identity_path),
        "registry_path": str(registry_path),
        "incoming_path": str(incoming_path),
        "knowledge_path": str(knowledge_path),
        "document_library_path": str(document_library_path),
        "issuer_layouts_path": str(issuer_layouts_path),
        "folder_layouts_path": str(folder_layouts_path),
        "cache_path": str(cache_path),
        "brain_created": brain_created or brain_identity_created,
        "registry_created": registry_created,
    }
