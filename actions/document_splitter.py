"""
Universal PDF document splitter.

Input:
- boundary results produced by document_boundary_detector.py

Output:
- <target folder>/split_documents/
- one PDF per detected logical document
- a new inventory.csv inside split_documents

Safety:
- never modifies or deletes source PDFs
- never overwrites an existing split file
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

from pypdf import PdfReader, PdfWriter

from actions.build_inventory import build_inventory


SPLIT_FOLDER_NAME = "split_documents"


def unique_output_path(output_path: Path) -> Path:
    """Prevent overwriting an existing split PDF."""
    if not output_path.exists():
        return output_path

    counter = 1

    while True:
        candidate = output_path.with_name(
            f"{output_path.stem}_copy{counter}{output_path.suffix}"
        )

        if not candidate.exists():
            return candidate

        counter += 1


def split_one_pdf(
    source_pdf: Path,
    documents: list[dict[str, Any]],
    output_folder: Path,
) -> list[dict[str, Any]]:
    """
    Split one source PDF using confirmed page ranges.

    Expected document format:

    {
        "document_number": 1,
        "start_page": 1,
        "end_page": 2,
        "page_count": 2
    }
    """
    source_pdf = source_pdf.expanduser().resolve()
    output_folder = output_folder.expanduser().resolve()

    if not source_pdf.exists():
        raise FileNotFoundError(
            f"Source PDF does not exist: {source_pdf}"
        )

    if source_pdf.suffix.lower() != ".pdf":
        raise ValueError(
            f"Source file is not a PDF: {source_pdf}"
        )

    output_folder.mkdir(
        parents=True,
        exist_ok=True,
    )

    reader = PdfReader(str(source_pdf))
    total_pages = len(reader.pages)

    created: list[dict[str, Any]] = []

    for document in documents:
        document_number = int(
            document["document_number"]
        )
        start_page = int(document["start_page"])
        end_page = int(document["end_page"])

        if start_page < 1:
            raise ValueError(
                f"Invalid start page {start_page} for {source_pdf.name}"
            )

        if end_page > total_pages:
            raise ValueError(
                f"End page {end_page} exceeds "
                f"{total_pages} pages in {source_pdf.name}"
            )

        if start_page > end_page:
            raise ValueError(
                f"Invalid page range "
                f"{start_page}-{end_page} for {source_pdf.name}"
            )

        output_name = (
            f"{source_pdf.stem}"
            f"_unit_{document_number:02d}.pdf"
        )

        output_path = unique_output_path(
            output_folder / output_name
        )

        write_pdf_page_range(
            source_pdf=source_pdf,
            start_page=start_page,
            end_page=end_page,
            output_path=output_path,
        )

        created.append({
            "source_pdf": str(source_pdf),
            "output_pdf": str(output_path),
            "output_filename": output_path.name,
            "document_number": document_number,
            "start_page": start_page,
            "end_page": end_page,
            "page_count": end_page - start_page + 1,
        })

    return created


def write_pdf_page_range(
    *,
    source_pdf: Path,
    start_page: int,
    end_page: int,
    output_path: Path,
) -> None:
    """Write one inclusive page range from a source PDF to an exact path."""
    source_pdf = source_pdf.expanduser().resolve()
    output_path = output_path.expanduser().resolve()
    reader = PdfReader(str(source_pdf))
    total_pages = len(reader.pages)

    if start_page < 1:
        raise ValueError(f"Invalid start page: {start_page}")

    if end_page > total_pages:
        raise ValueError(
            f"End page {end_page} exceeds source page count {total_pages}."
        )

    if start_page > end_page:
        raise ValueError(f"Invalid page range: {start_page}-{end_page}")

    output_path.parent.mkdir(parents=True, exist_ok=True)
    writer = PdfWriter()

    for page_index in range(start_page - 1, end_page):
        writer.add_page(reader.pages[page_index])

    with output_path.open("wb") as output_file:
        writer.write(output_file)


def split_boundary_results(
    target_folder: Path,
    boundary_results: list[dict[str, Any]],
) -> dict[str, Any]:
    """
    Split all PDFs that contain more than one detected document unit.

    boundary_results uses the structure returned by boundary_service.py:

    {
        "pdf": "...",
        "filename": "...",
        "boundary_result": {
            "document_count": 2,
            "documents": [...]
        }
    }
    """
    target_folder = target_folder.expanduser().resolve()

    if not target_folder.exists():
        raise FileNotFoundError(
            f"Target folder does not exist: {target_folder}"
        )

    split_folder = target_folder / SPLIT_FOLDER_NAME

    split_folder.mkdir(
        parents=True,
        exist_ok=True,
    )

    created_files: list[dict[str, Any]] = []
    skipped_files: list[dict[str, str]] = []
    errors: list[dict[str, str]] = []

    for item in boundary_results:
        if item.get("error"):
            errors.append({
                "pdf": str(item.get("pdf", "")),
                "error": str(item["error"]),
            })
            continue

        boundary_result = item.get(
            "boundary_result",
            {},
        )

        document_count = int(
            boundary_result.get(
                "document_count",
                0,
            )
        )

        if document_count <= 1:
            skipped_files.append({
                "pdf": str(item.get("pdf", "")),
                "reason": "Only one document unit detected",
            })
            continue

        source_pdf = Path(
            str(item["pdf"])
        )

        try:
            created_files.extend(
                split_one_pdf(
                    source_pdf=source_pdf,
                    documents=boundary_result["documents"],
                    output_folder=split_folder,
                )
            )
        except Exception as error:
            errors.append({
                "pdf": str(source_pdf),
                "error": str(error),
            })

    inventory_path = (
        split_folder
        / "inventory.csv"
    )

    indexed_count = build_inventory(
        shelf_root=split_folder,
        inventory_path=inventory_path,
        parsers=[],
        category_code="SPLIT",
    )

    return {
        "split_folder": str(split_folder),
        "inventory_path": str(inventory_path),
        "source_pdfs_split": len({
            item["source_pdf"]
            for item in created_files
        }),
        "split_files_created": len(created_files),
        "files_indexed": indexed_count,
        "created_files": created_files,
        "skipped_files": skipped_files,
        "errors": errors,
    }
