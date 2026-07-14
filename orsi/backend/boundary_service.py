from __future__ import annotations

from pathlib import Path
from typing import Any

from actions.document_boundary_detector import detect_document_boundaries
from actions.update_inventory_boundary import (
    update_inventory_boundaries,
)


def inspect_boundaries(
    target_folder: str,
    pdf_paths: list[str],
) -> dict[str, Any]:
    """
    Inspect approved PDFs and immediately persist the results
    into the existing inventory.csv.
    """

    folder = Path(target_folder).expanduser().resolve()

    inventory_path = (
        folder
        / "_orsi"
        / "inventory.csv"
    )

    results: list[dict[str, Any]] = []

    for pdf in pdf_paths:
        pdf_path = Path(pdf).expanduser().resolve()

        if not pdf_path.exists():
            continue

        try:
            boundary_result = detect_document_boundaries(
                pdf_path
            )

            results.append(
                {
                    "pdf": str(pdf_path),
                    "filename": pdf_path.name,
                    "boundary_result": boundary_result,
                }
            )

        except Exception as error:
            results.append(
                {
                    "pdf": str(pdf_path),
                    "filename": pdf_path.name,
                    "error": str(error),
                }
            )

    inventory_update = update_inventory_boundaries(
        inventory_path=inventory_path,
        boundary_results=results,
    )

    return {
        "pdfs_processed": len(results),
        "results": results,
        "inventory_path": str(inventory_path),
        "inventory_update": inventory_update,
    }