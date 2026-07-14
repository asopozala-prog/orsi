from __future__ import annotations

from pathlib import Path
from typing import Any

from actions.document_splitter import split_boundary_results


def create_split_documents(
    target_folder: str,
    boundary_results: list[dict[str, Any]],
) -> dict[str, Any]:
    """
    Create separate PDF units from approved boundary results.

    The original PDFs remain untouched.
    """

    folder = Path(target_folder).expanduser().resolve()

    if not folder.exists():
        raise FileNotFoundError(
            f"Target folder does not exist: {folder}"
        )

    if not folder.is_dir():
        raise NotADirectoryError(
            f"Not a folder: {folder}"
        )

    if not boundary_results:
        raise ValueError(
            "No boundary results were provided."
        )

    return split_boundary_results(
        target_folder=folder,
        boundary_results=boundary_results,
    )