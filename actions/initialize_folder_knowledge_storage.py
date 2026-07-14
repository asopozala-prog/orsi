"""Initialize Orsi folder-knowledge storage without overwriting data."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any


FILE_KNOWLEDGE_INITIAL: dict[str, Any] = {
    "purpose": (
        "Stores accumulated deeper knowledge about individual files. New "
        "investigations may add facts or update duplicated facts when "
        "stronger evidence becomes available."
    ),
    "status": "initialized",
    "files": {},
}
LAYOUT_KNOWLEDGE_INITIAL: dict[str, Any] = {
    "purpose": (
        "Stores human-reviewed document layout structures and extraction "
        "guidance learned from representative files."
    ),
    "status": "not_started",
    "layouts": [],
}


def validate_target_folder(target_folder: Path) -> Path:
    """Return a resolved existing target folder."""
    folder = target_folder.expanduser().resolve()

    if not folder.exists():
        raise FileNotFoundError(f"Target folder does not exist: {folder}")

    if not folder.is_dir():
        raise NotADirectoryError(f"Not a folder: {folder}")

    return folder


def write_json_if_missing(path: Path, value: dict[str, Any]) -> bool:
    """Write a JSON placeholder only when the file does not exist."""
    if path.exists():
        return False

    path.write_text(
        json.dumps(
            value,
            ensure_ascii=False,
            indent=2,
        )
        + "\n",
        encoding="utf-8",
    )
    return True


def initialize_folder_knowledge_storage(target_folder: Path) -> dict[str, object]:
    """Create _orsi/folder_knowledge and missing placeholder files."""
    folder = validate_target_folder(target_folder)
    orsi_folder = folder / "_orsi"
    knowledge_folder = orsi_folder / "folder_knowledge"

    knowledge_folder.mkdir(
        parents=True,
        exist_ok=True,
    )

    file_knowledge_path = knowledge_folder / "file_knowledge.json"
    layout_knowledge_path = knowledge_folder / "layout_knowledge.json"
    file_created = write_json_if_missing(
        file_knowledge_path,
        FILE_KNOWLEDGE_INITIAL,
    )
    layout_created = write_json_if_missing(
        layout_knowledge_path,
        LAYOUT_KNOWLEDGE_INITIAL,
    )

    return {
        "target_folder": str(folder),
        "orsi_folder": str(orsi_folder),
        "folder_knowledge_path": str(knowledge_folder),
        "file_knowledge_path": str(file_knowledge_path),
        "layout_knowledge_path": str(layout_knowledge_path),
        "file_knowledge_created": file_created,
        "layout_knowledge_created": layout_created,
    }
