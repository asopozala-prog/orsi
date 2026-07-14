"""
Universal visual layout discovery.

V1 purpose:
- Render page 1 of each PDF.
- Normalize the image.
- Measure coarse ink density across a fixed grid.
- Compare visual structure without relying on OCR.
- Group recurring layouts.
- Mark weak or unreadable pages as exceptions.

This module does not rename, move, or delete files.
"""

from __future__ import annotations

from pathlib import Path
from typing import Iterable
import math

import pypdfium2 as pdfium
from PIL import Image, ImageEnhance, ImageOps


CANVAS_WIDTH = 256
CANVAS_HEIGHT = 320

GRID_COLUMNS = 16
GRID_ROWS = 20

DEFAULT_DISTANCE_THRESHOLD = 0.16
MINIMUM_PAGE_VARIANCE = 0.01


def render_first_page(pdf_path: Path, scale: float = 1.5) -> Image.Image | None:
    """Render page 1 as a PIL image."""
    try:
        document = pdfium.PdfDocument(str(pdf_path))

        if len(document) == 0:
            return None

        page = document[0]
        return page.render(scale=scale).to_pil()

    except Exception:
        return None


def normalize_page_image(image: Image.Image) -> Image.Image:
    """
    Normalize a page while remaining tolerant of scans and photographs.

    Steps:
    - grayscale
    - automatic contrast
    - crop obvious white borders
    - preserve aspect ratio
    - place on fixed white canvas
    """
    grayscale = ImageOps.grayscale(image)
    grayscale = ImageOps.autocontrast(grayscale)
    grayscale = ImageEnhance.Contrast(grayscale).enhance(1.3)

    inverted = ImageOps.invert(grayscale)
    bounding_box = inverted.getbbox()

    if bounding_box:
        grayscale = grayscale.crop(bounding_box)

    grayscale.thumbnail(
        (CANVAS_WIDTH, CANVAS_HEIGHT),
        Image.Resampling.LANCZOS,
    )

    canvas = Image.new(
        "L",
        (CANVAS_WIDTH, CANVAS_HEIGHT),
        color=255,
    )

    offset_x = (CANVAS_WIDTH - grayscale.width) // 2
    offset_y = (CANVAS_HEIGHT - grayscale.height) // 2

    canvas.paste(grayscale, (offset_x, offset_y))

    return canvas


def calculate_block_density(image: Image.Image) -> tuple[float, ...]:
    """
    Divide the page into a fixed grid and calculate ink density per block.

    0.0 means almost completely white.
    1.0 means almost completely black.
    """
    block_width = image.width / GRID_COLUMNS
    block_height = image.height / GRID_ROWS

    densities: list[float] = []

    for row in range(GRID_ROWS):
        for column in range(GRID_COLUMNS):
            left = round(column * block_width)
            top = round(row * block_height)
            right = round((column + 1) * block_width)
            bottom = round((row + 1) * block_height)

            block = image.crop((left, top, right, bottom))
            pixels = list(block.getdata())

            if not pixels:
                densities.append(0.0)
                continue

            average_brightness = sum(pixels) / (255 * len(pixels))
            ink_density = 1.0 - average_brightness

            densities.append(round(ink_density, 4))

    return tuple(densities)


def fingerprint_variance(fingerprint: tuple[float, ...]) -> float:
    """Measure whether the page contains enough visible structure."""
    if not fingerprint:
        return 0.0

    average = sum(fingerprint) / len(fingerprint)

    return sum(
        (value - average) ** 2
        for value in fingerprint
    ) / len(fingerprint)


def visual_distance(
    first: tuple[float, ...],
    second: tuple[float, ...],
) -> float:
    """
    Return normalized Euclidean distance.

    Lower values mean more visually similar layouts.
    """
    if len(first) != len(second) or not first:
        return 1.0

    squared_difference = sum(
        (first_value - second_value) ** 2
        for first_value, second_value in zip(first, second)
    )

    return math.sqrt(squared_difference / len(first))


def inspect_visual_layout(pdf_path: Path) -> dict[str, object]:
    """Create visual-layout evidence for one PDF."""
    image = render_first_page(pdf_path)

    if image is None:
        return {
            "file_path": str(pdf_path),
            "file_name": pdf_path.name,
            "visual_status": "UNREADABLE",
            "visual_confidence": "NONE",
            "fingerprint": (),
            "variance": 0.0,
        }

    normalized = normalize_page_image(image)
    fingerprint = calculate_block_density(normalized)
    variance = fingerprint_variance(fingerprint)

    if variance < MINIMUM_PAGE_VARIANCE:
        status = "WEAK_VISUAL_STRUCTURE"
        confidence = "LOW"
    else:
        status = "OK"
        confidence = "MEDIUM"

    return {
        "file_path": str(pdf_path),
        "file_name": pdf_path.name,
        "visual_status": status,
        "visual_confidence": confidence,
        "fingerprint": fingerprint,
        "variance": round(variance, 6),
    }


def group_visual_layouts(
    pdf_paths: Iterable[Path],
    *,
    distance_threshold: float = DEFAULT_DISTANCE_THRESHOLD,
) -> list[dict[str, object]]:
    """
    Group PDFs by coarse visual structure.

    Pages that cannot be read or have weak structure become exceptions.
    """
    groups: list[dict[str, object]] = []
    exceptions: list[dict[str, object]] = []

    for pdf_path in sorted(pdf_paths):
        record = inspect_visual_layout(pdf_path)

        if record["visual_status"] != "OK":
            exceptions.append(record)
            continue

        fingerprint = record["fingerprint"]
        matching_group = None
        best_distance = None

        for group in groups:
            representative = group["representative_fingerprint"]
            distance = visual_distance(fingerprint, representative)

            if distance <= distance_threshold:
                if best_distance is None or distance < best_distance:
                    matching_group = group
                    best_distance = distance

        if matching_group is None:
            groups.append({
                "layout_id": "",
                "representative_file": str(pdf_path),
                "representative_fingerprint": fingerprint,
                "files": [record],
            })
        else:
            record["distance_to_representative"] = round(
                best_distance or 0.0,
                4,
            )
            matching_group["files"].append(record)

    groups.sort(
        key=lambda group: len(group["files"]),
        reverse=True,
    )

    for index, group in enumerate(groups, start=1):
        group["layout_id"] = f"VISUAL_LAYOUT_{index:03d}"
        group["file_count"] = len(group["files"])

    if exceptions:
        groups.append({
            "layout_id": "VISUAL_EXCEPTIONS",
            "representative_file": "",
            "representative_fingerprint": (),
            "files": exceptions,
            "file_count": len(exceptions),
        })

    return groups


def discover_visual_layouts_in_folder(
    folder: Path,
    *,
    distance_threshold: float = DEFAULT_DISTANCE_THRESHOLD,
) -> list[dict[str, object]]:
    """Discover recurring visual layouts in all PDFs inside a folder."""
    folder = folder.expanduser().resolve()

    if not folder.exists():
        raise FileNotFoundError(f"Folder does not exist: {folder}")

    if not folder.is_dir():
        raise NotADirectoryError(f"Not a folder: {folder}")

    pdf_paths = [
        path
        for path in folder.rglob("*")
        if path.is_file()
        and path.suffix.lower() == ".pdf"
        and "_orsi" not in path.relative_to(folder).parts
    ]

    return group_visual_layouts(
        pdf_paths,
        distance_threshold=distance_threshold,
    )