from pathlib import Path
from typing import Any

from actions.build_initial_folder_inventory import (
    build_initial_folder_inventory,
)
from actions.inspect_folder_preview import inspect_folder_preview


def preview_folder(
    target_folder: Path,
) -> dict[str, Any]:
    """Return the reusable folder preview action result."""
    return inspect_folder_preview(target_folder)


def inspect_folder(
    target_folder: Path,
) -> dict[str, Any]:
    """Return the reusable initial inventory action result."""
    return build_initial_folder_inventory(
        target_folder,
        refresh_folder_tree=False,
    )
