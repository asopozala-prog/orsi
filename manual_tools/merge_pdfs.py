# Merge multiple PDF files into one validated output PDF.

from __future__ import annotations

import os
import tempfile
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Sequence

try:
    from pypdf import PdfReader, PdfWriter
except ImportError as exc:
    raise ImportError(
        "merge_pdfs requires the 'pypdf' package. "
        "Install it with: python -m pip install pypdf"
    ) from exc


@dataclass(frozen=True)
class MergeResult:
    """Structured result returned by merge_pdfs."""

    success: bool
    output_path: str | None
    message: str
    source_files: list[str]
    page_count: int

    def to_dict(self) -> dict[str, object]:
        """Return the result as a plain dictionary."""

        return asdict(self)


def _validate_pdf_paths(pdf_paths: Sequence[str | Path]) -> list[Path]:
    """Validate and normalize input PDF paths."""

    if not pdf_paths:
        raise ValueError("At least one PDF file is required.")

    normalized_paths: list[Path] = []

    for raw_path in pdf_paths:
        path = Path(raw_path).expanduser().resolve()

        if not path.exists():
            raise FileNotFoundError(f"PDF file does not exist: {path}")

        if not path.is_file():
            raise ValueError(f"Expected a file, but received: {path}")

        if path.suffix.lower() != ".pdf":
            raise ValueError(f"File is not a PDF: {path}")

        normalized_paths.append(path)

    return normalized_paths


def _apply_merge_order(
    pdf_paths: list[Path],
    merge_order: Sequence[int] | None,
) -> list[Path]:
    """
    Apply a one-based merge order.

    Example:
        pdf_paths = [a.pdf, b.pdf, c.pdf]
        merge_order = [3, 1, 2]
        result = [c.pdf, a.pdf, b.pdf]
    """

    if merge_order is None:
        return pdf_paths

    expected_indexes = set(range(1, len(pdf_paths) + 1))
    supplied_indexes = list(merge_order)

    if len(supplied_indexes) != len(pdf_paths):
        raise ValueError(
            "Merge order must include every selected PDF exactly once."
        )

    if any(not isinstance(index, int) or isinstance(index, bool) for index in supplied_indexes):
        raise ValueError("Merge order must contain only whole numbers.")

    if len(set(supplied_indexes)) != len(supplied_indexes):
        raise ValueError("Merge order contains duplicate index numbers.")

    supplied_set = set(supplied_indexes)

    if supplied_set != expected_indexes:
        missing = sorted(expected_indexes - supplied_set)
        invalid = sorted(supplied_set - expected_indexes)

        details: list[str] = []

        if missing:
            details.append(f"missing indexes: {missing}")

        if invalid:
            details.append(f"invalid indexes: {invalid}")

        raise ValueError(
            "Merge order is not valid; " + ", ".join(details) + "."
        )

    return [pdf_paths[index - 1] for index in supplied_indexes]


def merge_pdfs(
    pdf_paths: Sequence[str | Path],
    output_path: str | Path,
    merge_order: Sequence[int] | None = None,
    overwrite: bool = False,
) -> dict[str, object]:
    """
    Merge PDF files into one output PDF.

    Args:
        pdf_paths:
            PDF files to merge.

        output_path:
            Destination path for the merged PDF.

        merge_order:
            Optional one-based ordering such as [3, 1, 2].
            When omitted, the input list order is used.

        overwrite:
            Allow replacement of an existing output file.

    Returns:
        A structured dictionary containing:
        - success
        - output_path
        - message
        - source_files
        - page_count

    The output is written to a temporary file first and moved into place
    only after the merge succeeds.
    """

    normalized_sources: list[Path] = []
    temporary_path: Path | None = None

    try:
        normalized_sources = _validate_pdf_paths(pdf_paths)
        ordered_sources = _apply_merge_order(
            normalized_sources,
            merge_order,
        )

        destination = Path(output_path).expanduser().resolve()

        if destination.suffix.lower() != ".pdf":
            raise ValueError("Output path must end with .pdf.")

        if destination.exists() and not overwrite:
            raise FileExistsError(
                f"Output file already exists: {destination}"
            )

        source_set = {path.resolve() for path in normalized_sources}

        if destination in source_set:
            raise ValueError(
                "The output path cannot be one of the source PDF files."
            )

        destination.parent.mkdir(parents=True, exist_ok=True)

        writer = PdfWriter()
        page_count = 0

        for source_path in ordered_sources:
            reader = PdfReader(str(source_path))

            if reader.is_encrypted:
                try:
                    unlocked = reader.decrypt("")
                except Exception as exc:
                    raise ValueError(
                        f"Encrypted PDF cannot be opened: {source_path}"
                    ) from exc

                if not unlocked:
                    raise ValueError(
                        f"Password-protected PDF cannot be merged: {source_path}"
                    )

            for page in reader.pages:
                writer.add_page(page)
                page_count += 1

        if page_count == 0:
            raise ValueError("The selected PDF files contain no pages.")

        file_descriptor, temporary_name = tempfile.mkstemp(
            prefix=f".{destination.stem}_",
            suffix=".pdf",
            dir=destination.parent,
        )
        os.close(file_descriptor)

        temporary_path = Path(temporary_name)

        with temporary_path.open("wb") as output_file:
            writer.write(output_file)

        os.replace(temporary_path, destination)
        temporary_path = None

        return MergeResult(
            success=True,
            output_path=str(destination),
            message=f"Merged {len(ordered_sources)} PDFs successfully.",
            source_files=[str(path) for path in ordered_sources],
            page_count=page_count,
        ).to_dict()

    except Exception as exc:
        return MergeResult(
            success=False,
            output_path=None,
            message=str(exc),
            source_files=[str(path) for path in normalized_sources],
            page_count=0,
        ).to_dict()

    finally:
        if temporary_path is not None and temporary_path.exists():
            temporary_path.unlink()