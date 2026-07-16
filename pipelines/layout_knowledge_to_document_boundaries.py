"""Pipeline from folder layout knowledge to document-boundary JSON."""

from __future__ import annotations

import argparse
import csv
import json
from pathlib import Path
from tempfile import NamedTemporaryFile
from typing import Any

from actions.detect_document_boundaries_from_layout import (
    detect_document_boundaries_from_layout,
)
from actions.load_managed_folder_context import load_managed_folder_context


def _read_json_object(path: Path) -> dict[str, Any]:
    value = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(value, dict):
        raise ValueError(f"Expected a JSON object: {path}")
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


def _inventory_rows(path: Path) -> list[dict[str, str]]:
    with path.open("r", encoding="utf-8", newline="") as handle:
        return [
            {key: value or "" for key, value in row.items()}
            for row in csv.DictReader(handle)
        ]


def _resolve_pdf_path(
    *,
    filename: str,
    rows: list[dict[str, str]],
    target_folder: Path,
) -> Path | None:
    for row in rows:
        current_path = row.get("current_path", "")
        original_filename = row.get("original_filename", "")
        path = Path(current_path)
        if (
            original_filename == filename
            or path.name == filename
            or current_path == filename
        ):
            return path if path.is_absolute() else target_folder / path
    return None


def _suspected_files(folder_analysis: dict[str, Any]) -> list[str]:
    suspected = folder_analysis.get("suspected_multi_document_files", [])
    if not isinstance(suspected, list):
        return []

    filenames: list[str] = []
    for item in suspected:
        if isinstance(item, dict) and isinstance(item.get("filename"), str):
            filenames.append(item["filename"])
    return filenames


def run_layout_knowledge_to_document_boundaries(
    target_folder: Path,
    *,
    output_path: Path | None = None,
) -> dict[str, object]:
    """Detect suspected multi-document PDF boundaries for one managed folder."""
    context = load_managed_folder_context(target_folder)
    target_folder = context["target_folder"]
    inventory_path = context["inventory_path"]
    folder_analysis_path = context["folder_analysis_path"]
    layout_knowledge_path = context["layout_knowledge_path"]
    brain_path = context["brain_path"]
    output_path = output_path or context["document_boundaries_path"]
    assert isinstance(target_folder, Path)
    assert isinstance(inventory_path, Path)
    assert isinstance(folder_analysis_path, Path)
    assert isinstance(layout_knowledge_path, Path)
    assert isinstance(brain_path, Path)
    assert isinstance(output_path, Path)

    rows = _inventory_rows(inventory_path)
    folder_analysis = _read_json_object(folder_analysis_path)
    files: list[dict[str, object]] = []

    for filename in _suspected_files(folder_analysis):
        source_pdf = _resolve_pdf_path(
            filename=filename,
            rows=rows,
            target_folder=target_folder,
        )

        if source_pdf is None:
            files.append(
                {
                    "filename": filename,
                    "source_pdf": "",
                    "boundary_result": "uncertain",
                    "confidence": 0.0,
                    "documents": [],
                    "cautions": ["filename not found in inventory"],
                }
            )
            continue

        result = detect_document_boundaries_from_layout(
            source_pdf,
            layout_knowledge_path=layout_knowledge_path,
            orsi_brain_path=brain_path,
        )
        result["filename"] = filename
        files.append(result)

    boundary_report = {
        "target_folder": str(target_folder),
        "layout_knowledge_path": str(layout_knowledge_path),
        "folder_analysis_path": str(folder_analysis_path),
        "files": files,
    }
    _write_json_atomic(output_path, boundary_report)

    return {
        "target_folder": str(target_folder),
        "output_path": str(output_path),
        "files_processed": len(files),
        "confirmed_multi_document": sum(
            1
            for item in files
            if item.get("boundary_result") == "confirmed_multi_document"
        ),
        "uncertain": sum(
            1
            for item in files
            if item.get("boundary_result") == "uncertain"
        ),
    }


def main() -> None:
    """Run the pipeline from the command line."""
    parser = argparse.ArgumentParser(
        description="Detect document boundaries from managed-folder layout knowledge.",
    )
    parser.add_argument("target_folder", type=Path)
    parser.add_argument("--output-path", type=Path, default=None)
    args = parser.parse_args()

    result = run_layout_knowledge_to_document_boundaries(
        args.target_folder,
        output_path=args.output_path,
    )
    print(f"document boundaries written: {result['output_path']}")
    print(f"files processed: {result['files_processed']}")
    print(f"confirmed multi-document: {result['confirmed_multi_document']}")
    print(f"uncertain: {result['uncertain']}")


if __name__ == "__main__":
    main()
