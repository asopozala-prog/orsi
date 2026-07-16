"""Register a human-approved folder with the central Orsi Brain."""

from __future__ import annotations

import csv
import json
import os
from pathlib import Path
from typing import Any
from uuid import uuid4

from actions.initialize_orsi_brain import (
    BRAIN_IDENTITY_FILENAME,
    MANAGED_FOLDERS_FILENAME,
    MANAGED_FOLDERS_HEADER,
    initialize_orsi_brain,
    read_json_object,
    utc_now_iso,
    validate_managed_repository_root,
)


ORSI_BRAIN_FOLDER_NAME = "orsi_brain"
FOLDER_IDENTITY_FILENAME = "folder_identity.json"


class ManagedFolderRegistrationError(RuntimeError):
    """Raised for safe managed-folder registration failures."""


def validate_folder_code(folder_code: str) -> str:
    """Validate a 2-4 character uppercase folder namespace."""
    code = folder_code.strip()

    if len(code) < 2 or len(code) > 4:
        raise ManagedFolderRegistrationError(
            "Folder code must contain 2 to 4 characters."
        )

    if not code.isascii() or not code.isalpha() or not code.isupper():
        raise ManagedFolderRegistrationError(
            "Folder code must use uppercase ASCII letters only."
        )

    return code


def validate_display_name(display_name: str) -> str:
    """Validate and normalize display name whitespace."""
    normalized = display_name.strip()

    if not normalized:
        raise ManagedFolderRegistrationError(
            "Display name must not be empty."
        )

    return normalized


def path_is_relative_to(path: Path, parent: Path) -> bool:
    """Return whether path is inside parent."""
    try:
        path.relative_to(parent)
    except ValueError:
        return False

    return True


def validate_target_folder(
    target_folder: Path,
    *,
    managed_repository_root: Path,
    brain_folder: Path,
) -> Path:
    """Validate a human-approved target folder."""
    target = target_folder.expanduser().resolve()

    if not target.exists():
        raise FileNotFoundError(
            f"Target folder does not exist: {target}"
        )

    if not target.is_dir():
        raise NotADirectoryError(
            f"Target folder is not a directory: {target}"
        )

    if target == managed_repository_root:
        raise ManagedFolderRegistrationError(
            "Target folder must not be the managed repository root."
        )

    if not path_is_relative_to(target, managed_repository_root):
        raise ManagedFolderRegistrationError(
            "Target folder must be inside the managed repository root."
        )

    if path_is_relative_to(target, brain_folder):
        raise ManagedFolderRegistrationError(
            "Target folder must not be inside orsi_brain."
        )

    relative_parts = target.relative_to(managed_repository_root).parts

    if any(part.startswith("_") for part in relative_parts):
        raise ManagedFolderRegistrationError(
            "Target folder must not be underscore-prefixed internal storage."
        )

    return target


def brain_identity_path(managed_repository_root: Path) -> Path:
    """Return the default brain identity path."""
    return (
        managed_repository_root
        / ORSI_BRAIN_FOLDER_NAME
        / BRAIN_IDENTITY_FILENAME
    )


def registry_path(managed_repository_root: Path) -> Path:
    """Return the default managed-folder registry path."""
    return (
        managed_repository_root
        / ORSI_BRAIN_FOLDER_NAME
        / MANAGED_FOLDERS_FILENAME
    )


def folder_identity_path(target_folder: Path) -> Path:
    """Return the local folder identity path."""
    return target_folder / "_orsi" / FOLDER_IDENTITY_FILENAME


def validate_brain_identity(identity: dict[str, Any]) -> str:
    """Validate brain identity and return its UUID."""
    brain_uuid = identity.get("brain_uuid")

    if not isinstance(brain_uuid, str) or not brain_uuid:
        raise ManagedFolderRegistrationError(
            "Brain identity is missing brain_uuid."
        )

    return brain_uuid


def validate_folder_identity(
    identity: dict[str, Any],
    *,
    brain_uuid: str,
    folder_code: str,
) -> None:
    """Validate an existing local folder identity."""
    required_strings = [
        "schema_version",
        "folder_code",
        "folder_uuid",
        "display_name",
        "registered_name",
        "current_path",
        "brain_uuid",
        "brain_registry_path",
        "registered_at",
        "last_verified_at",
        "status",
    ]

    for field_name in required_strings:
        if not isinstance(identity.get(field_name), str):
            raise ManagedFolderRegistrationError(
                f"Folder identity field is missing or invalid: {field_name}"
            )

    if identity["schema_version"] != "1.0":
        raise ManagedFolderRegistrationError(
            "Unsupported folder identity schema version."
        )

    if identity["brain_uuid"] != brain_uuid:
        raise ManagedFolderRegistrationError(
            "Existing folder identity belongs to another Orsi Brain."
        )

    if identity["folder_code"] != folder_code:
        raise ManagedFolderRegistrationError(
            "Existing folder identity uses a different folder code."
        )


def read_registry_rows(path: Path) -> list[dict[str, str]]:
    """Read and validate all registry rows."""
    with path.open(newline="", encoding="utf-8") as input_file:
        reader = csv.DictReader(input_file)

        if reader.fieldnames != MANAGED_FOLDERS_HEADER:
            raise ManagedFolderRegistrationError(
                "managed_folders.csv has an invalid header."
            )

        rows: list[dict[str, str]] = []

        for row_number, row in enumerate(reader, start=2):
            if None in row:
                raise ManagedFolderRegistrationError(
                    f"managed_folders.csv row {row_number} is malformed."
                )

            clean_row: dict[str, str] = {}

            for field_name in MANAGED_FOLDERS_HEADER:
                value = row.get(field_name)

                if value is None:
                    raise ManagedFolderRegistrationError(
                        f"managed_folders.csv row {row_number} is malformed."
                    )

                clean_row[field_name] = value

            rows.append(clean_row)

    validate_registry_integrity(rows)
    return rows


def validate_registry_integrity(rows: list[dict[str, str]]) -> None:
    """Validate registry uniqueness and required values."""
    seen_codes: set[str] = set()
    seen_uuids: set[str] = set()

    for row in rows:
        folder_code = row["folder_code"]
        folder_uuid = row["folder_uuid"]
        current_path = row["current_path"]

        if not folder_code or not folder_uuid or not current_path:
            raise ManagedFolderRegistrationError(
                "managed_folders.csv contains a malformed row."
            )

        if folder_code in seen_codes:
            raise ManagedFolderRegistrationError(
                f"Duplicate folder code in registry: {folder_code}"
            )

        if folder_uuid in seen_uuids:
            raise ManagedFolderRegistrationError(
                f"Duplicate folder UUID in registry: {folder_uuid}"
            )

        seen_codes.add(folder_code)
        seen_uuids.add(folder_uuid)


def validate_registration_conflicts(
    rows: list[dict[str, str]],
    *,
    folder_code: str,
    folder_uuid: str,
    current_path: Path,
) -> None:
    """Validate registry conflicts for the requested registration."""
    current_path_text = str(current_path)

    for row in rows:
        if row["folder_code"] == folder_code and row["folder_uuid"] != folder_uuid:
            raise ManagedFolderRegistrationError(
                "Another folder already uses the supplied folder code."
            )

        if (
            row["current_path"] == current_path_text
            and row["folder_uuid"] != folder_uuid
        ):
            raise ManagedFolderRegistrationError(
                "Another folder already uses the same current path."
            )


def write_json_atomic(path: Path, value: dict[str, Any]) -> None:
    """Write a JSON object atomically."""
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary_path = path.with_name(f".{path.name}.tmp")
    temporary_path.write_text(
        json.dumps(value, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    os.replace(temporary_path, path)


def write_registry_atomic(path: Path, rows: list[dict[str, str]]) -> None:
    """Write managed_folders.csv atomically."""
    validate_registry_integrity(rows)
    temporary_path = path.with_name(f".{path.name}.tmp")

    with temporary_path.open("w", newline="", encoding="utf-8") as output_file:
        writer = csv.DictWriter(
            output_file,
            fieldnames=MANAGED_FOLDERS_HEADER,
        )
        writer.writeheader()
        writer.writerows(rows)

    os.replace(temporary_path, path)


def build_folder_identity(
    *,
    folder_code: str,
    folder_uuid: str,
    display_name: str,
    target_folder: Path,
    brain_uuid: str,
    registry: Path,
    registered_at: str,
    verified_at: str,
) -> dict[str, str]:
    """Build a local folder identity object."""
    return {
        "schema_version": "1.0",
        "folder_code": folder_code,
        "folder_uuid": folder_uuid,
        "display_name": display_name,
        "registered_name": target_folder.name,
        "current_path": str(target_folder),
        "brain_uuid": brain_uuid,
        "brain_registry_path": str(registry),
        "registered_at": registered_at,
        "last_verified_at": verified_at,
        "status": "active",
    }


def upsert_registry_row(
    rows: list[dict[str, str]],
    *,
    folder_code: str,
    folder_uuid: str,
    display_name: str,
    target_folder: Path,
    registered_at: str,
    verified_at: str,
) -> tuple[list[dict[str, str]], bool]:
    """Insert or update a registry row."""
    replacement = {
        "folder_code": folder_code,
        "folder_uuid": folder_uuid,
        "display_name": display_name,
        "current_path": str(target_folder),
        "status": "active",
        "registered_at": registered_at,
        "last_verified_at": verified_at,
        "knowledge_path": str(target_folder / "_orsi" / "folder_knowledge"),
        "layout_namespace": f"{folder_code}-LAYOUT",
    }

    updated_rows = list(rows)

    for index, row in enumerate(updated_rows):
        if row["folder_uuid"] == folder_uuid:
            updated_rows[index] = replacement
            return updated_rows, False

    updated_rows.append(replacement)
    return updated_rows, True


def register_managed_folder(
    managed_repository_root: Path,
    target_folder: Path,
    *,
    folder_code: str,
    display_name: str,
) -> dict[str, object]:
    """Register one human-approved folder under Orsi Brain management."""
    code = validate_folder_code(folder_code)
    name = validate_display_name(display_name)
    root = validate_managed_repository_root(managed_repository_root)
    initialize_orsi_brain(root)

    brain_folder = root / ORSI_BRAIN_FOLDER_NAME
    target = validate_target_folder(
        target_folder,
        managed_repository_root=root,
        brain_folder=brain_folder,
    )
    identity_path = folder_identity_path(target)
    brain_identity = read_json_object(brain_identity_path(root))
    brain_uuid = validate_brain_identity(brain_identity)
    registry = registry_path(root)
    rows = read_registry_rows(registry)
    verified_at = utc_now_iso()
    registration_created = not identity_path.exists()

    if identity_path.exists():
        folder_identity = read_json_object(identity_path)
        validate_folder_identity(
            folder_identity,
            brain_uuid=brain_uuid,
            folder_code=code,
        )
        folder_uuid = folder_identity["folder_uuid"]
        registered_at = folder_identity["registered_at"]
    else:
        folder_uuid = str(uuid4())
        registered_at = verified_at

    validate_registration_conflicts(
        rows,
        folder_code=code,
        folder_uuid=folder_uuid,
        current_path=target,
    )

    updated_identity = build_folder_identity(
        folder_code=code,
        folder_uuid=folder_uuid,
        display_name=name,
        target_folder=target,
        brain_uuid=brain_uuid,
        registry=registry,
        registered_at=registered_at,
        verified_at=verified_at,
    )
    updated_rows, registry_row_created = upsert_registry_row(
        rows,
        folder_code=code,
        folder_uuid=folder_uuid,
        display_name=name,
        target_folder=target,
        registered_at=registered_at,
        verified_at=verified_at,
    )

    write_json_atomic(identity_path, updated_identity)
    write_registry_atomic(registry, updated_rows)

    return {
        "folder_code": code,
        "folder_uuid": folder_uuid,
        "display_name": name,
        "current_path": str(target),
        "folder_identity_path": str(identity_path),
        "registry_path": str(registry),
        "registration_created": registration_created,
        "registry_row_created": registry_row_created,
    }
