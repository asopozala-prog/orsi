"""Apply a reviewed document rename plan with dry-run as the default."""

from __future__ import annotations

import csv
from datetime import datetime, timezone
import json
from pathlib import Path
from tempfile import NamedTemporaryFile
from typing import Any


APPLYABLE_STATUSES = {"ready", "collision_resolved"}


def _read_json_object(path: Path) -> dict[str, Any]:
    value = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(value, dict):
        raise ValueError(f"Rename plan must be a JSON object: {path}")
    return value


def _write_json_atomic(path: Path, value: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with NamedTemporaryFile(
        "w",
        encoding="utf-8",
        dir=path.parent,
        delete=False,
    ) as handle:
        temporary_path = Path(handle.name)
        json.dump(value, handle, ensure_ascii=False, indent=2)
        handle.write("\n")
    temporary_path.replace(path)


def _read_inventory(path: Path) -> tuple[list[dict[str, str]], list[str]]:
    with path.open("r", encoding="utf-8", newline="") as handle:
        reader = csv.DictReader(handle)
        return [
            {key: value or "" for key, value in row.items()}
            for row in reader
        ], list(reader.fieldnames or [])


def _write_inventory_atomic(
    *,
    path: Path,
    rows: list[dict[str, str]],
    fieldnames: list[str],
) -> None:
    with NamedTemporaryFile(
        "w",
        encoding="utf-8",
        newline="",
        dir=path.parent,
        delete=False,
    ) as handle:
        temporary_path = Path(handle.name)
        writer = csv.DictWriter(handle, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)
    temporary_path.replace(path)


def _audit_path(rename_plan_path: Path) -> Path:
    target_folder = rename_plan_path.parents[2]
    history_path = target_folder / "_orsi" / "history"
    timestamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    return history_path / f"document_rename_audit_{timestamp}.json"


def apply_document_rename_plan(
    rename_plan_path: Path,
    *,
    apply: bool = False,
) -> dict[str, object]:
    """Dry-run or apply ready rename-plan entries."""
    rename_plan_path = rename_plan_path.expanduser().resolve()
    plan = _read_json_object(rename_plan_path)
    inventory_path = Path(str(plan.get("inventory_path", ""))).expanduser()
    if not inventory_path.is_absolute():
        inventory_path = rename_plan_path.parent / inventory_path
    inventory_path = inventory_path.resolve()
    items = plan.get("items", [])

    if not isinstance(items, list):
        raise ValueError("Rename plan items must be a list.")

    candidates = [
        item
        for item in items
        if isinstance(item, dict)
        and item.get("status") in APPLYABLE_STATUSES
    ]
    audit_entries: list[dict[str, object]] = []

    if not apply:
        return {
            "rename_plan_path": str(rename_plan_path),
            "apply": False,
            "eligible": len(candidates),
            "renamed": 0,
            "audit_path": None,
        }

    rows, fieldnames = _read_inventory(inventory_path)
    current_path_updates: dict[str, str] = {}

    for item in candidates:
        source_path = Path(str(item.get("current_path", ""))).expanduser()
        planned_path = Path(str(item.get("planned_path", ""))).expanduser()

        if not source_path.exists():
            raise FileNotFoundError(f"Rename source does not exist: {source_path}")

        if planned_path.exists():
            raise FileExistsError(f"Rename target already exists: {planned_path}")

        source_path.rename(planned_path)
        current_path_updates[str(source_path)] = str(planned_path)
        audit_entries.append(
            {
                "file_id": item.get("file_id", ""),
                "from": str(source_path),
                "to": str(planned_path),
                "status": "renamed",
            }
        )

    for row in rows:
        current_path = row.get("current_path", "")
        if current_path in current_path_updates:
            row["current_path"] = current_path_updates[current_path]

    if current_path_updates:
        _write_inventory_atomic(
            path=inventory_path,
            rows=rows,
            fieldnames=fieldnames,
        )

    audit_path = _audit_path(rename_plan_path)
    _write_json_atomic(
        audit_path,
        {
            "rename_plan_path": str(rename_plan_path),
            "inventory_path": str(inventory_path),
            "renamed": len(audit_entries),
            "items": audit_entries,
        },
    )

    return {
        "rename_plan_path": str(rename_plan_path),
        "apply": True,
        "eligible": len(candidates),
        "renamed": len(audit_entries),
        "audit_path": str(audit_path),
    }
