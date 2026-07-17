"""FastAPI surface for 🐌 Orsi's pipeline-backed Stage-1 backend."""

from __future__ import annotations

import csv
import json
from pathlib import Path
import subprocess

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel, field_validator

from manual_tools.file_information import file_information
from manual_tools.merge_pdfs import merge_pdfs
from orsi.backend.stage1_orchestrator import run_stage1
from orsi.backend.stage1_progress_service import (
    inspect_stage1_progress,
    read_stage1_report_if_complete,
    start_stage1_run,
)
from orsi.backend.stage1_status_service import inspect_stage1_status
from pipelines.folder_to_managed_folder_registration import (
    run_folder_to_managed_folder_registration,
)


APP_ROOT = Path(__file__).resolve().parents[1]
INDEX_FILE = APP_ROOT / "frontend" / "index.html"

app = FastAPI(title="🐌 Orsi")


def path_is_relative_to(path: Path, parent: Path) -> bool:
    """Return whether a path is inside a parent path."""
    try:
        path.relative_to(parent)
    except ValueError:
        return False

    return True


def managed_folder_status(folder_path: Path) -> dict[str, object]:
    """Verify managed-folder status from folder identity and registry only."""
    try:
        folder = folder_path.expanduser().resolve()
    except OSError:
        return {"managed": False}

    identity_path = folder / "_orsi" / "folder_identity.json"

    if not folder.is_dir() or not identity_path.is_file():
        return {"managed": False}

    try:
        identity = json.loads(identity_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {"managed": False}

    if not isinstance(identity, dict):
        return {"managed": False}

    folder_uuid = identity.get("folder_uuid")
    folder_code = identity.get("folder_code")
    display_name = identity.get("display_name")
    current_path = identity.get("current_path")
    registry_path_value = identity.get("brain_registry_path")

    if not all(
        isinstance(value, str) and value.strip()
        for value in (
            folder_uuid,
            folder_code,
            display_name,
            current_path,
            registry_path_value,
        )
    ):
        return {"managed": False}

    registry_path = Path(str(registry_path_value)).expanduser()
    if not registry_path.is_absolute():
        registry_path = folder / registry_path
    registry_path = registry_path.resolve()

    if not registry_path.is_file():
        return {"managed": False}

    try:
        with registry_path.open("r", newline="", encoding="utf-8") as input_file:
            rows = list(csv.DictReader(input_file))
    except OSError:
        return {"managed": False}

    for row in rows:
        row_path = row.get("current_path", "")
        try:
            row_current_path = Path(row_path).expanduser().resolve()
        except OSError:
            continue

        if (
            row.get("folder_uuid") == folder_uuid
            and row_current_path == folder
            and row.get("status") == "active"
        ):
            return {
                "managed": True,
                "folder_code": folder_code,
                "display_name": display_name,
                "folder_uuid": folder_uuid,
            }

    return {"managed": False}


def read_registration_summary(target_folder: Path) -> dict[str, str] | None:
    """Read verified safe registration fields when a folder is managed."""
    status = managed_folder_status(target_folder)

    if not status.get("managed"):
        return None

    folder_code = status.get("folder_code")
    display_name = status.get("display_name")
    folder_uuid = status.get("folder_uuid")

    if not all(isinstance(value, str) for value in (folder_code, display_name, folder_uuid)):
        return None

    return {
        "folder_code": folder_code,
        "display_name": display_name,
        "folder_uuid": folder_uuid,
    }


def require_managed_folder(folder_path: Path) -> Path:
    """Return a verified managed folder or raise a safe HTTP error."""
    folder = folder_path.expanduser().resolve()
    status = managed_folder_status(folder)

    if not status.get("managed"):
        raise HTTPException(
            status_code=400,
            detail="Choose a registered managed folder first.",
        )

    return folder


def require_file_inside_folder(file_path: Path, folder_path: Path) -> Path:
    """Return a selected file path after managed-folder containment checks."""
    selected = file_path.expanduser().resolve()

    if not selected.is_file():
        raise HTTPException(
            status_code=400,
            detail="Choose a file inside the selected managed folder.",
        )

    if not path_is_relative_to(selected, folder_path):
        raise HTTPException(
            status_code=400,
            detail="Choose a file inside the selected managed folder.",
        )

    return selected


def verified_managed_folder_for_file(file_path: Path) -> Path:
    """Return the nearest verified managed folder for a selected file."""
    selected = file_path.expanduser().resolve()

    for folder in selected.parents:
        if managed_folder_status(folder).get("managed"):
            return folder

    raise HTTPException(
        status_code=400,
        detail="File Information is available only inside registered managed folders.",
    )
    try:
        value = json.loads(identity_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None

    if not isinstance(value, dict):
        return None

    folder_code = value.get("folder_code")
    display_name = value.get("display_name")

    if not isinstance(folder_code, str) or not isinstance(display_name, str):
        return None

    return {
        "folder_code": folder_code,
        "display_name": display_name,
    }


class Stage1StatusRequest(BaseModel):
    """Request body for artifact-based Stage-1 status inspection."""

    folder_path: str


class Stage1RunRequest(BaseModel):
    """Request body for running or resuming Stage 1."""

    folder_path: str
    resume_from_stage: int | None = None

    @field_validator("resume_from_stage")
    @classmethod
    def validate_resume_from_stage(
        cls,
        value: int | None,
    ) -> int | None:
        """Require explicit resume stages to be in the Stage-1 range."""
        if value is not None and value not in range(1, 10):
            raise ValueError("resume_from_stage must be between 1 and 9.")
        return value


class Stage1ProgressRequest(BaseModel):
    """Request body for Stage-1 progress polling."""

    folder_path: str


class MergePdfsRequest(BaseModel):
    """Request body for the manual Merge PDFs action."""

    pdf_paths: list[str]
    output_path: str
    merge_order: list[int] | None = None


class ManagedFolderRegistrationRequest(BaseModel):
    """Request body for registering a completed Stage-1 folder."""

    folder_path: str
    folder_code: str
    display_name: str


class FileInformationRequest(BaseModel):
    """Request body for the read-only File Information manual tool."""

    selected_file_path: str


class FileInformationChooseRequest(BaseModel):
    """Request body for choosing a file inside a managed folder."""

    folder_path: str


def infer_managed_repository_root(target_folder: Path) -> Path:
    """
    Infer the managed repository root for a selected folder.

    If an Orsi Brain already exists in an ancestor, reuse that ancestor.
    Otherwise use the selected folder's parent so registration can initialize
    the brain without changing the existing registration action contract.
    """
    target = target_folder.expanduser().resolve()

    for ancestor in target.parents:
        if (ancestor / "orsi_brain").is_dir():
            return ancestor

    return target.parent


def choose_folder_path(prompt: str) -> Path:
    """Open the native macOS folder picker."""
    apple_script = f"""
    set selectedFolder to choose folder with prompt "{prompt}"
    return POSIX path of selectedFolder
    """

    result = subprocess.run(
        ["osascript", "-e", apple_script],
        capture_output=True,
        text=True,
        check=False,
    )

    if result.returncode != 0:
        raise HTTPException(
            status_code=400,
            detail="Folder selection cancelled.",
        )

    return Path(result.stdout.strip())


def choose_pdf_paths(prompt: str) -> list[str]:
    """Open the native macOS multiple-PDF picker."""
    apple_script = f"""
    set selectedFiles to choose file with prompt "{prompt}" of type {{"com.adobe.pdf", "PDF", "pdf"}} with multiple selections allowed
    set outputPaths to ""
    repeat with selectedFile in selectedFiles
        set outputPaths to outputPaths & POSIX path of selectedFile & linefeed
    end repeat
    return outputPaths
    """

    result = subprocess.run(
        ["osascript", "-e", apple_script],
        capture_output=True,
        text=True,
        check=False,
    )

    if result.returncode != 0:
        raise HTTPException(
            status_code=400,
            detail="PDF selection cancelled.",
        )

    return [
        line.strip()
        for line in result.stdout.splitlines()
        if line.strip()
    ]


def choose_file_path(prompt: str, default_folder: Path | None = None) -> str:
    """Open the native macOS one-file picker."""
    default_location = ""

    if default_folder is not None:
        safe_default = str(default_folder).replace('"', "")
        default_location = f' default location POSIX file "{safe_default}"'

    apple_script = f"""
    set selectedFile to choose file with prompt "{prompt}"{default_location}
    return POSIX path of selectedFile
    """

    result = subprocess.run(
        ["osascript", "-e", apple_script],
        capture_output=True,
        text=True,
        check=False,
    )

    if result.returncode != 0:
        raise HTTPException(
            status_code=400,
            detail="File selection cancelled.",
        )

    return result.stdout.strip()


def choose_merge_output_path(prompt: str) -> str:
    """Open the native macOS save-path picker for merged PDFs."""
    apple_script = f"""
    set selectedFile to choose file name with prompt "{prompt}" default name "merged.pdf"
    return POSIX path of selectedFile
    """

    result = subprocess.run(
        ["osascript", "-e", apple_script],
        capture_output=True,
        text=True,
        check=False,
    )

    if result.returncode != 0:
        raise HTTPException(
            status_code=400,
            detail="Output selection cancelled.",
        )

    return result.stdout.strip()


def safe_folder_preview(folder_path: Path) -> dict[str, object]:
    """Return safe folder-path metadata without running Stage 1."""
    folder = folder_path.expanduser().resolve()

    if not folder.exists():
        raise FileNotFoundError(f"Target folder does not exist: {folder}")

    if not folder.is_dir():
        raise NotADirectoryError(f"Target path is not a directory: {folder}")

    direct_entries = list(folder.iterdir())
    return {
        "folder_path": str(folder),
        "folder_name": folder.name,
        "direct_entry_count": len(direct_entries),
        "direct_folder_count": sum(1 for item in direct_entries if item.is_dir()),
        "direct_file_count": sum(1 for item in direct_entries if item.is_file()),
    }


@app.get("/")
def home() -> FileResponse:
    """Return the 🐌 Orsi browser UI."""
    return FileResponse(INDEX_FILE)


@app.post("/api/choose-folder")
def choose_folder() -> dict[str, object]:
    """Choose a folder without starting Stage 1."""
    folder_path = choose_folder_path(
        "Choose the exact folder 🐌 Orsi should inspect"
    )

    try:
        return safe_folder_preview(folder_path)
    except (
        FileNotFoundError,
        NotADirectoryError,
        PermissionError,
    ) as error:
        raise HTTPException(
            status_code=400,
            detail=str(error),
        ) from error


@app.post("/api/stage1/status")
def stage1_status(
    request: Stage1StatusRequest,
) -> dict[str, object]:
    """Return artifact-based Stage-1 status for a folder."""
    try:
        target = Path(request.folder_path).expanduser().resolve()
        status = inspect_stage1_status(target)
        report_text = read_stage1_report_if_complete(target)
        if report_text:
            status["report_text"] = report_text
        registration = read_registration_summary(target)
        if registration:
            status["registration"] = registration
        return status
    except (
        FileNotFoundError,
        NotADirectoryError,
        PermissionError,
        ValueError,
    ) as error:
        raise HTTPException(
            status_code=400,
            detail=str(error),
        ) from error


@app.post("/api/managed-folder/status")
def inspect_managed_folder(
    request: Stage1StatusRequest,
) -> dict[str, object]:
    """Return read-only managed-folder status from identity and registry."""
    return managed_folder_status(Path(request.folder_path))


@app.post("/api/stage1/register-managed-folder")
def register_completed_stage1_folder(
    request: ManagedFolderRegistrationRequest,
) -> dict[str, object]:
    """Register a completed Stage-1 folder with the existing pipeline."""
    try:
        target = Path(request.folder_path).expanduser().resolve()
        status = inspect_stage1_status(target)

        if status.get("next_stage") is not None:
            raise ValueError("Stage 1 must complete before folder registration.")

        summary = run_folder_to_managed_folder_registration(
            infer_managed_repository_root(target),
            target,
            folder_code=request.folder_code,
            display_name=request.display_name,
        )
        summary["registered"] = True
        return summary
    except (
        FileNotFoundError,
        NotADirectoryError,
        PermissionError,
        RuntimeError,
        ValueError,
    ) as error:
        raise HTTPException(
            status_code=400,
            detail=str(error),
        ) from error


@app.post("/api/stage1/start")
def stage1_start(
    request: Stage1RunRequest,
) -> dict[str, object]:
    """Start Stage 1 in a worker thread and return progress state."""
    try:
        return start_stage1_run(
            Path(request.folder_path),
            resume_from_stage=request.resume_from_stage,
        )
    except (
        FileNotFoundError,
        NotADirectoryError,
        PermissionError,
        ValueError,
    ) as error:
        raise HTTPException(
            status_code=400,
            detail=str(error),
        ) from error


@app.post("/api/stage1/progress")
def stage1_progress(
    request: Stage1ProgressRequest,
) -> dict[str, object]:
    """Return current in-memory Stage-1 progress for a selected folder."""
    try:
        return inspect_stage1_progress(Path(request.folder_path))
    except (
        FileNotFoundError,
        NotADirectoryError,
        PermissionError,
        ValueError,
    ) as error:
        raise HTTPException(
            status_code=400,
            detail=str(error),
        ) from error


@app.post("/api/stage1/run")
def stage1_run(
    request: Stage1RunRequest,
) -> dict[str, object]:
    """Run or resume Stage 1 synchronously."""
    try:
        return run_stage1(
            Path(request.folder_path),
            resume_from_stage=request.resume_from_stage,
        )
    except (
        FileNotFoundError,
        NotADirectoryError,
        PermissionError,
        ValueError,
    ) as error:
        raise HTTPException(
            status_code=400,
            detail=str(error),
        ) from error


@app.post("/api/manual/merge-pdfs/choose-files")
def choose_merge_pdf_files() -> dict[str, object]:
    """Choose source PDF paths for the manual Merge PDFs action."""
    pdf_paths = choose_pdf_paths(
        "Choose the PDF files 🐌 Orsi should merge"
    )
    return {
        "pdf_paths": pdf_paths,
        "count": len(pdf_paths),
    }


@app.post("/api/manual/merge-pdfs/choose-output")
def choose_merge_pdf_output() -> dict[str, object]:
    """Choose output path for the manual Merge PDFs action."""
    return {
        "output_path": choose_merge_output_path(
            "Choose where 🐌 Orsi should save the merged PDF"
        )
    }


@app.post("/api/manual/file-information/choose-file")
def choose_file_information_file(
    request: FileInformationChooseRequest,
) -> dict[str, object]:
    """Choose one file from the selected managed folder."""
    managed_folder = require_managed_folder(Path(request.folder_path))
    selected_file = Path(
        choose_file_path(
            "Choose a file inside this managed folder",
            default_folder=managed_folder,
        )
    )
    return {
        "selected_file_path": str(
            require_file_inside_folder(selected_file, managed_folder)
        )
    }


@app.post("/api/manual/file-information")
def read_file_information(
    request: FileInformationRequest,
) -> dict[str, object]:
    """Return read-only information for one managed-folder file."""
    try:
        selected_file = Path(request.selected_file_path)
        verified_managed_folder_for_file(selected_file)
        return file_information(selected_file)
    except (
        FileNotFoundError,
        NotADirectoryError,
        PermissionError,
        RuntimeError,
        ValueError,
    ) as error:
        raise HTTPException(
            status_code=400,
            detail=str(error),
        ) from error


@app.post("/api/manual/merge-pdfs")
def merge_pdf_files(
    request: MergePdfsRequest,
) -> dict[str, object]:
    """Run the manual Merge PDFs action."""
    if not request.pdf_paths:
        raise HTTPException(
            status_code=400,
            detail="Select at least one PDF file.",
        )

    if not request.output_path.strip():
        raise HTTPException(
            status_code=400,
            detail="Choose an output path for the merged PDF.",
        )

    return merge_pdfs(
        pdf_paths=request.pdf_paths,
        output_path=request.output_path,
        merge_order=request.merge_order,
    )
