from pathlib import Path
from typing import Any
import subprocess

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel

from orsi.backend.boundary_service import inspect_boundaries
from orsi.backend.inspection_service import inspect_folder, preview_folder
from orsi.backend.resume_service import inspect_folder_status
from orsi.backend.split_service import create_split_documents


APP_ROOT = Path(__file__).resolve().parents[1]
INDEX_FILE = APP_ROOT / "frontend" / "index.html"

app = FastAPI(title="Orsi")


class FolderRequest(BaseModel):
    folder_path: str


class BoundaryRequest(BaseModel):
    target_folder: str
    pdf_paths: list[str]


class SplitRequest(BaseModel):
    target_folder: str
    boundary_results: list[dict[str, Any]]


def choose_folder_path(prompt: str) -> Path:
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


@app.get("/")
def home() -> FileResponse:
    return FileResponse(INDEX_FILE)


@app.post("/api/choose-folder")
def choose_folder() -> dict:
    folder_path = choose_folder_path(
        "Choose the exact folder Orsi should inspect"
    )

    try:
        return preview_folder(folder_path)
    except (
        FileNotFoundError,
        NotADirectoryError,
        PermissionError,
    ) as error:
        raise HTTPException(
            status_code=400,
            detail=str(error),
        ) from error


@app.post("/api/resume-folder")
def resume_folder(
    request: FolderRequest,
) -> dict:
    folder_path = Path(request.folder_path)

    if not request.folder_path.strip():
        folder_path = choose_folder_path(
            "Choose the exact existing folder Orsi should resume"
        )

    try:
        return inspect_folder_status(folder_path)
    except (
        FileNotFoundError,
        NotADirectoryError,
        PermissionError,
    ) as error:
        raise HTTPException(
            status_code=400,
            detail=str(error),
        ) from error


@app.post("/api/inspect-folder")
def inspect_selected_folder(
    request: FolderRequest,
) -> dict:
    try:
        return inspect_folder(
            Path(request.folder_path)
        )
    except (
        FileNotFoundError,
        NotADirectoryError,
        PermissionError,
    ) as error:
        raise HTTPException(
            status_code=400,
            detail=str(error),
        ) from error


@app.post("/api/detect-boundaries")
def detect_boundaries(
    request: BoundaryRequest,
) -> dict:
    if not request.pdf_paths:
        raise HTTPException(
            status_code=400,
            detail="No PDF files were selected.",
        )

    return inspect_boundaries(
        target_folder=request.target_folder,
        pdf_paths=request.pdf_paths,
    )


@app.post("/api/split-documents")
def split_documents(
    request: SplitRequest,
) -> dict:
    try:
        return create_split_documents(
            target_folder=request.target_folder,
            boundary_results=request.boundary_results,
        )
    except (
        FileNotFoundError,
        NotADirectoryError,
        ValueError,
        PermissionError,
    ) as error:
        raise HTTPException(
            status_code=400,
            detail=str(error),
        ) from error
