"""Convert Stage-1 folder analysis into canonical document boundaries."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from tempfile import NamedTemporaryFile
from typing import Any

from pypdf import PdfReader


BOUNDARY_SCHEMA_VERSION = "1.0"


class Stage1DocumentBoundaryError(RuntimeError):
    """Raised when Stage-1 boundary conversion cannot proceed safely."""


def default_folder_analysis_path(target_folder: Path) -> Path:
    """Return the default Stage-1 folder-analysis JSON path."""
    return (
        target_folder.expanduser().resolve()
        / "_orsi"
        / "folder_knowledge"
        / "folder_analysis_result.json"
    )


def default_output_path(target_folder: Path) -> Path:
    """Return the default canonical document-boundaries JSON path."""
    return (
        target_folder.expanduser().resolve()
        / "_orsi"
        / "folder_knowledge"
        / "document_boundaries.json"
    )


def read_json_object(path: Path) -> dict[str, Any]:
    """Read one UTF-8 JSON object."""
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError as error:
        raise Stage1DocumentBoundaryError(
            f"Folder-analysis JSON does not exist: {path}"
        ) from error
    except json.JSONDecodeError as error:
        raise Stage1DocumentBoundaryError(
            f"Folder-analysis JSON is invalid: {path}"
        ) from error

    if not isinstance(value, dict):
        raise Stage1DocumentBoundaryError(
            "Folder-analysis JSON must contain an object."
        )

    return value


def write_json_atomic(path: Path, value: dict[str, Any]) -> None:
    """Write JSON atomically in the destination directory."""
    path.parent.mkdir(parents=True, exist_ok=True)

    with NamedTemporaryFile(
        "w",
        encoding="utf-8",
        dir=path.parent,
        delete=False,
    ) as output:
        temporary_path = Path(output.name)
        json.dump(value, output, ensure_ascii=False, indent=2)
        output.write("\n")

    temporary_path.replace(path)


def is_generated_path(path: Path, target_folder: Path) -> bool:
    """Return whether a path is inside Stage-1 generated output folders."""
    try:
        relative_parts = path.relative_to(target_folder).parts
    except ValueError:
        return False

    return bool(relative_parts) and relative_parts[0] in {
        "_orsi",
        "split_documents",
    }


def resolve_unique_pdf(
    *,
    target_folder: Path,
    filename: str,
) -> tuple[Path | None, list[str]]:
    """Resolve one exact PDF filename recursively and conservatively."""
    matches = [
        path.expanduser().resolve()
        for path in target_folder.rglob(filename)
        if path.is_file()
        and path.name == filename
        and path.suffix.casefold() == ".pdf"
        and not is_generated_path(path, target_folder)
    ]

    if len(matches) == 1:
        return matches[0], []

    if not matches:
        return None, ["source PDF does not exist or filename did not match exactly"]

    return None, ["source filename matches multiple PDFs"]


def pdf_page_count(path: Path) -> int:
    """Return the actual PDF page count."""
    return len(PdfReader(str(path)).pages)


def positive_int(value: Any) -> int | None:
    """Return a positive integer or None."""
    if isinstance(value, bool) or not isinstance(value, int) or value < 1:
        return None

    return value


def normalized_documents(documents: Any) -> list[dict[str, object]]:
    """Return only document entries with usable primitive fields."""
    if not isinstance(documents, list):
        return []

    normalized: list[dict[str, object]] = []

    for item in documents:
        if not isinstance(item, dict):
            continue

        document_number = positive_int(item.get("document_number"))
        start_page = positive_int(item.get("start_page"))
        end_page = positive_int(item.get("end_page"))
        document_type = item.get("suspected_document_type")

        if (
            document_number is None
            or start_page is None
            or end_page is None
            or not isinstance(document_type, str)
            or not document_type.strip()
        ):
            continue

        normalized.append(
            {
                "document_number": document_number,
                "start_page": start_page,
                "end_page": end_page,
                "suspected_document_type": document_type.strip(),
            }
        )

    return normalized


def validate_complete_ranges(
    *,
    documents: list[dict[str, object]],
    page_count: int,
) -> list[str]:
    """Return validation cautions for suspected document ranges."""
    cautions: list[str] = []

    if len(documents) < 2:
        return ["fewer than two suspected document units"]

    expected_start = 1

    for index, document in enumerate(documents, start=1):
        document_number = document["document_number"]
        start_page = document["start_page"]
        end_page = document["end_page"]

        if document_number != index:
            cautions.append("document numbers are not sequential from 1")
            break

        if start_page != expected_start:
            if start_page <= expected_start - 1:
                cautions.append("document ranges overlap")
            else:
                cautions.append("document ranges contain gaps")
            break

        if end_page < start_page:
            cautions.append("document range end_page is before start_page")
            break

        if end_page > page_count:
            cautions.append("document range exceeds actual PDF page count")
            break

        if end_page - start_page + 1 < 1:
            cautions.append("document range length is invalid")
            break

        expected_start = end_page + 1

    if not cautions and expected_start != page_count + 1:
        cautions.append("final document range does not end at actual PDF page count")

    return cautions


def build_boundary_result(
    *,
    target_folder: Path,
    suspected_file: dict[str, Any],
) -> dict[str, object]:
    """Build one canonical Stage-1 boundary result."""
    filename = suspected_file.get("filename")
    documents = normalized_documents(suspected_file.get("suspected_documents"))
    source_pdf: Path | None = None
    cautions: list[str] = []

    if not isinstance(filename, str) or not filename.strip():
        cautions.append("suspected file lacks a filename")
    else:
        source_pdf, resolve_cautions = resolve_unique_pdf(
            target_folder=target_folder,
            filename=filename.strip(),
        )
        cautions.extend(resolve_cautions)

    if source_pdf is not None:
        try:
            page_count = pdf_page_count(source_pdf)
        except Exception:
            page_count = 0
            cautions.append("source PDF page count could not be read")

        if page_count > 0:
            cautions.extend(
                validate_complete_ranges(
                    documents=documents,
                    page_count=page_count,
                )
            )

    if not documents:
        cautions.append("no valid suspected document ranges were provided")

    confirmed = source_pdf is not None and not cautions

    return {
        "source_pdf": str(source_pdf) if source_pdf is not None else "",
        "boundary_result": (
            "confirmed_multi_document"
            if confirmed
            else "uncertain"
        ),
        "confidence": 1.0 if confirmed else 0.0,
        "issuer": "",
        "documents": documents,
        "cautions": cautions,
    }


def build_stage1_document_boundaries(
    target_folder: Path,
    *,
    folder_analysis_path: Path | None = None,
    output_path: Path | None = None,
) -> dict[str, object]:
    """Convert Stage-1 folder analysis into canonical document boundaries."""
    target = target_folder.expanduser().resolve()

    if not target.exists():
        raise FileNotFoundError(f"Target folder does not exist: {target}")

    if not target.is_dir():
        raise NotADirectoryError(f"Target path is not a folder: {target}")

    resolved_input = (
        folder_analysis_path.expanduser().resolve()
        if folder_analysis_path is not None
        else default_folder_analysis_path(target)
    )
    resolved_output = (
        output_path.expanduser().resolve()
        if output_path is not None
        else default_output_path(target)
    )
    analysis = read_json_object(resolved_input)
    suspected_files = analysis.get("suspected_multi_document_files")

    if not isinstance(suspected_files, list):
        raise Stage1DocumentBoundaryError(
            "folder_analysis_result.json must contain suspected_multi_document_files."
        )

    results = [
        build_boundary_result(
            target_folder=target,
            suspected_file=item,
        )
        for item in suspected_files
        if isinstance(item, dict)
    ]
    boundary_output = {
        "schema_version": BOUNDARY_SCHEMA_VERSION,
        "results": results,
    }
    write_json_atomic(resolved_output, boundary_output)

    confirmed_count = sum(
        1
        for item in results
        if item.get("boundary_result") == "confirmed_multi_document"
    )
    uncertain_count = sum(
        1
        for item in results
        if item.get("boundary_result") == "uncertain"
    )

    return {
        "target_folder": str(target),
        "folder_analysis_path": str(resolved_input),
        "output_path": str(resolved_output),
        "suspected_files_received": len(suspected_files),
        "results_written": len(results),
        "confirmed_multi_document_count": confirmed_count,
        "uncertain_count": uncertain_count,
    }


def parse_arguments() -> argparse.Namespace:
    """Parse command-line arguments."""
    parser = argparse.ArgumentParser(
        description="Convert Stage-1 folder analysis into document boundaries."
    )
    parser.add_argument("target_folder", type=Path)
    parser.add_argument("--folder-analysis", type=Path, default=None)
    parser.add_argument("--output", type=Path, default=None)
    return parser.parse_args()


def main() -> int:
    """Run the Stage-1 boundary bridge CLI."""
    arguments = parse_arguments()

    try:
        summary = build_stage1_document_boundaries(
            arguments.target_folder,
            folder_analysis_path=arguments.folder_analysis,
            output_path=arguments.output,
        )
    except Exception as error:
        print(f"safe error: {error}")
        return 1

    print(f"target folder: {summary['target_folder']}")
    print(f"suspected files received: {summary['suspected_files_received']}")
    print(
        "confirmed multi-document count: "
        f"{summary['confirmed_multi_document_count']}"
    )
    print(f"uncertain count: {summary['uncertain_count']}")
    print(f"boundary output path: {summary['output_path']}")
    print("success: Stage-1 document boundaries built")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
