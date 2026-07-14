"""Reusable Orsi folder preview action."""

from __future__ import annotations

import argparse
from collections import Counter
from pathlib import Path
from typing import Any

from pypdf import PdfReader

from actions.folder_tree_builder import build_folder_tree


ORSI_FOLDER_NAME = "_orsi"

INTERNAL_FOLDER_NAMES = {
    "__pycache__",
    ".git",
    ".venv",
}

MANY_PAGES_THRESHOLD = 4
LARGE_PDF_SIZE_BYTES = 10 * 1024 * 1024


def validate_folder(target_folder: Path) -> Path:
    """Return a resolved existing folder path."""
    target_folder = target_folder.expanduser().resolve()

    if not target_folder.exists():
        raise FileNotFoundError(
            f"Folder does not exist: {target_folder}"
        )

    if not target_folder.is_dir():
        raise NotADirectoryError(
            f"Not a folder: {target_folder}"
        )

    return target_folder


def is_internal_path(
    path: Path,
    target_folder: Path,
) -> bool:
    """Return whether a path belongs to Orsi/internal storage."""
    relative_parts = path.relative_to(target_folder).parts

    return any(
        part.startswith("_")
        or part in INTERNAL_FOLDER_NAMES
        for part in relative_parts
    )


def collect_folder_items(
    target_folder: Path,
) -> tuple[list[Path], list[Path]]:
    """Collect visible files and folders below a target folder."""
    files: list[Path] = []
    folders: list[Path] = []

    for path in target_folder.rglob("*"):
        if is_internal_path(path, target_folder):
            continue

        if path.is_file():
            files.append(path)
        elif path.is_dir():
            folders.append(path)

    return files, folders


def estimate_inspection_seconds(files: list[Path]) -> int:
    """Estimate inspection time from visible file types."""
    seconds = 1.0

    for path in files:
        suffix = path.suffix.lower()

        if suffix == ".pdf":
            seconds += 2.0
        elif suffix in {
            ".jpg",
            ".jpeg",
            ".png",
            ".tif",
            ".tiff",
            ".heic",
        }:
            seconds += 2.0
        else:
            seconds += 0.05

    return max(1, round(seconds))


def count_file_types(files: list[Path]) -> dict[str, int]:
    """Count visible files by suffix."""
    counts = Counter(
        path.suffix.lower() if path.suffix else "[no extension]"
        for path in files
    )

    return dict(sorted(counts.items()))


def get_pdf_page_count(path: Path) -> int | None:
    """Return PDF page count, or None if unreadable."""
    try:
        return len(PdfReader(str(path)).pages)
    except Exception:
        return None


def inspect_pdf_workload(
    files: list[Path],
) -> dict[str, Any]:
    """Inspect lightweight PDF workload and boundary candidates."""
    pdf_records: list[dict[str, Any]] = []

    for path in files:
        if path.suffix.lower() != ".pdf":
            continue

        page_count = get_pdf_page_count(path)
        size_bytes = path.stat().st_size
        reasons: list[str] = []

        if (
            page_count is not None
            and page_count >= MANY_PAGES_THRESHOLD
        ):
            reasons.append(f"{page_count} pages")

        if size_bytes >= LARGE_PDF_SIZE_BYTES:
            reasons.append(
                f"{size_bytes / (1024 * 1024):.1f} MB"
            )

        pdf_records.append({
            "current_path": str(path),
            "original_filename": path.name,
            "size_bytes": size_bytes,
            "page_count": page_count,
            "boundary_candidate_reasons": reasons,
        })

    readable_page_counts = [
        record["page_count"]
        for record in pdf_records
        if record["page_count"] is not None
    ]

    largest_pdf = None

    if pdf_records:
        largest_pdf = max(
            pdf_records,
            key=lambda record: record["size_bytes"],
        )

    boundary_candidates = [
        record
        for record in pdf_records
        if record["boundary_candidate_reasons"]
    ]

    boundary_candidates.sort(
        key=lambda record: (
            record["page_count"] or 0,
            record["size_bytes"],
        ),
        reverse=True,
    )

    return {
        "pdf_count": len(pdf_records),
        "total_pdf_pages": sum(readable_page_counts),
        "unreadable_pdf_count": (
            len(pdf_records) - len(readable_page_counts)
        ),
        "largest_pdf": largest_pdf,
        "boundary_candidate_count": len(boundary_candidates),
        "boundary_candidates": boundary_candidates,
    }


def inspect_folder_preview(
    target_folder: Path,
) -> dict[str, Any]:
    """Create folder tree and return reusable preview metadata."""
    target_folder = validate_folder(target_folder)

    orsi_dir = target_folder / ORSI_FOLDER_NAME
    folder_tree_path = orsi_dir / "folder_tree.txt"

    orsi_dir.mkdir(exist_ok=True)

    build_folder_tree(
        shelf_root=target_folder,
        output_path=folder_tree_path,
    )

    files, folders = collect_folder_items(target_folder)
    pdf_workload = inspect_pdf_workload(files)

    return {
        "target_folder": str(target_folder),
        "files_found": len(files),
        "folders_found": len(folders),
        "file_types": count_file_types(files),
        "estimated_seconds": estimate_inspection_seconds(files),
        "folder_tree_path": str(folder_tree_path),
        **pdf_workload,
    }


def parse_arguments() -> argparse.Namespace:
    """Parse command-line arguments."""
    parser = argparse.ArgumentParser(
        description="Preview a folder and create _orsi/folder_tree.txt."
    )
    parser.add_argument(
        "target_folder",
        type=Path,
        help="Target folder to preview.",
    )
    return parser.parse_args()


def main() -> int:
    """Run the folder preview CLI."""
    arguments = parse_arguments()

    try:
        summary = inspect_folder_preview(arguments.target_folder)
    except Exception as error:
        print(f"safe error: {error}")
        return 1

    print(f"target folder: {summary['target_folder']}")
    print(f"folder tree: {summary['folder_tree_path']}")
    print(f"files found: {summary['files_found']}")
    print(f"folders found: {summary['folders_found']}")
    print(f"estimated seconds: {summary['estimated_seconds']}")
    print(f"PDF count: {summary['pdf_count']}")
    print(f"total PDF pages: {summary['total_pdf_pages']}")
    print(f"unreadable PDF count: {summary['unreadable_pdf_count']}")
    print(
        "boundary candidate count: "
        f"{summary['boundary_candidate_count']}"
    )
    print("success: folder preview complete")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
