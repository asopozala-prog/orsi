"""Load read-only paths and identity metadata for one managed folder."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any


class ManagedFolderContextError(RuntimeError):
    """Raised when a managed folder identity cannot be trusted."""


def _require_text(
    identity: dict[str, Any],
    key: str,
    *,
    identity_path: Path,
) -> str:
    value = identity.get(key)

    if not isinstance(value, str) or not value.strip():
        raise ManagedFolderContextError(
            f"folder_identity.json is missing {key}: {identity_path}"
        )

    return value.strip()


def _read_identity(identity_path: Path) -> dict[str, Any]:
    try:
        raw_value = json.loads(identity_path.read_text(encoding="utf-8"))
    except FileNotFoundError as error:
        raise ManagedFolderContextError(
            f"Managed folder identity does not exist: {identity_path}"
        ) from error
    except json.JSONDecodeError as error:
        raise ManagedFolderContextError(
            f"Managed folder identity is not valid JSON: {identity_path}"
        ) from error

    if not isinstance(raw_value, dict):
        raise ManagedFolderContextError(
            f"Managed folder identity must be a JSON object: {identity_path}"
        )

    return raw_value


def _resolve_brain_path(
    *,
    registry_path: Path,
    managed_repository_root: Path | None,
) -> Path:
    registry_path = registry_path.expanduser()

    if not registry_path.is_absolute():
        if managed_repository_root is None:
            raise ManagedFolderContextError(
                "Relative brain_registry_path requires managed_repository_root."
            )
        registry_path = managed_repository_root.expanduser() / registry_path

    registry_path = registry_path.resolve()

    if registry_path.name != "managed_folders.csv":
        raise ManagedFolderContextError(
            f"Unexpected managed-folder registry path: {registry_path}"
        )

    brain_path = registry_path.parent

    if not brain_path.exists() or not brain_path.is_dir():
        raise ManagedFolderContextError(
            f"Orsi Brain path from registry does not exist: {brain_path}"
        )

    return brain_path


def load_managed_folder_context(
    target_folder: Path,
    *,
    managed_repository_root: Path | None = None,
) -> dict[str, object]:
    """Return read-only managed-folder paths and identity metadata."""
    target_folder = target_folder.expanduser().resolve()
    orsi_folder = target_folder / "_orsi"
    folder_identity_path = orsi_folder / "folder_identity.json"
    identity = _read_identity(folder_identity_path)

    folder_code = _require_text(
        identity,
        "folder_code",
        identity_path=folder_identity_path,
    )
    folder_uuid = _require_text(
        identity,
        "folder_uuid",
        identity_path=folder_identity_path,
    )
    brain_uuid = _require_text(
        identity,
        "brain_uuid",
        identity_path=folder_identity_path,
    )
    brain_registry_path = Path(
        _require_text(
            identity,
            "brain_registry_path",
            identity_path=folder_identity_path,
        )
    )
    brain_path = _resolve_brain_path(
        registry_path=brain_registry_path,
        managed_repository_root=managed_repository_root,
    )
    folder_knowledge_path = orsi_folder / "folder_knowledge"

    return {
        "target_folder": target_folder,
        "orsi_folder": orsi_folder,
        "folder_identity_path": folder_identity_path,
        "folder_code": folder_code,
        "folder_uuid": folder_uuid,
        "brain_uuid": brain_uuid,
        "brain_registry_path": brain_path / "managed_folders.csv",
        "brain_path": brain_path,
        "inventory_path": orsi_folder / "inventory.csv",
        "layout_knowledge_path": (
            folder_knowledge_path / "layout_knowledge.json"
        ),
        "issuer_layout_candidate_path": (
            folder_knowledge_path / "issuer_layout_schema_candidate.json"
        ),
        "folder_analysis_path": (
            folder_knowledge_path / "folder_analysis_result.json"
        ),
        "document_boundaries_path": (
            folder_knowledge_path / "document_boundaries.json"
        ),
        "document_rename_plan_path": (
            folder_knowledge_path / "document_rename_plan.json"
        ),
        "document_library_path": (
            brain_path
            / "knowledge"
            / "document_library"
            / "german_document_library_complete.json"
        ),
        "split_documents_path": target_folder / "split_documents",
        "history_path": orsi_folder / "history",
    }
