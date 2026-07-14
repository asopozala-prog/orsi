"""
Document layout analysis V2.

Canon:
    layout = stable structure + decisive keys

Pipeline:
1. Render page 1.
2. Normalize scan/photo quality.
3. Detect visual regions.
4. OCR each region independently.
5. Extract decisive textual keys.
6. Classify each region after OCR.
7. Produce an explainable page-level LayoutRecord.

This module never renames, moves, or deletes files.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Any
import re
import subprocess

import cv2
import numpy as np
import pypdfium2 as pdfium
from PIL import Image, ImageOps


TESSERACT_PATH = Path("/opt/local/bin/tesseract")
OCR_LANGUAGE = "deu+eng"

RENDER_SCALE = 2.0
MIN_BLOCK_AREA_RATIO = 0.0004
MAX_BLOCK_AREA_RATIO = 0.85
MIN_BLOCK_WIDTH = 20
MIN_BLOCK_HEIGHT = 8


TITLE_KEYS = {
    "KONTOAUSZUG",
    "RECHNUNG",
    "BESCHEID",
    "MAHNUNG",
    "VERTRAG",
    "ABRECHNUNG",
    "BESTÄTIGUNG",
}

ISSUER_KEYS = {
    "1822DIREKT",
    "N26",
    "FIDOR",
    "DKB",
    "COMMERZBANK",
}

METADATA_KEYS = {
    "IBAN",
    "BIC",
    "KUNDENNUMMER",
    "RECHNUNGSNUMMER",
    "AKTENZEICHEN",
    "VERTRAGSNUMMER",
}


@dataclass
class LayoutBlock:
    block_id: int

    role: str
    role_confidence: float
    role_reasons: list[str]

    x: int
    y: int
    width: int
    height: int

    x_ratio: float
    y_ratio: float
    width_ratio: float
    height_ratio: float

    ink_density: float
    ocr_text: str
    decisive_keys: list[str]


@dataclass
class LayoutRecord:
    file_path: str

    page_width: int
    page_height: int
    page_ratio: float

    block_count: int
    probable_issuer: str
    probable_document_type: str
    probable_title: str

    decisive_keys: list[str]
    layout_confidence: float
    confidence_reasons: list[str]

    blocks: list[dict[str, Any]]


def render_first_page(pdf_path: Path) -> Image.Image:
    document = pdfium.PdfDocument(str(pdf_path))

    if len(document) == 0:
        raise ValueError(f"PDF has no pages: {pdf_path}")

    page = document[0]

    return page.render(scale=RENDER_SCALE).to_pil().convert("RGB")


def normalize_page(image: Image.Image) -> np.ndarray:
    grayscale = np.array(ImageOps.grayscale(image))
    grayscale = cv2.normalize(
        grayscale,
        None,
        0,
        255,
        cv2.NORM_MINMAX,
    )

    binary = cv2.adaptiveThreshold(
        grayscale,
        255,
        cv2.ADAPTIVE_THRESH_GAUSSIAN_C,
        cv2.THRESH_BINARY_INV,
        31,
        15,
    )

    points = np.column_stack(np.where(binary > 0))

    if len(points) > 100:
        angle = cv2.minAreaRect(
            points[:, ::-1].astype(np.float32)
        )[-1]

        if angle < -45:
            angle = 90 + angle

        if abs(angle) <= 8:
            height, width = grayscale.shape
            center = (width // 2, height // 2)

            matrix = cv2.getRotationMatrix2D(
                center,
                angle,
                1.0,
            )

            grayscale = cv2.warpAffine(
                grayscale,
                matrix,
                (width, height),
                flags=cv2.INTER_CUBIC,
                borderMode=cv2.BORDER_CONSTANT,
                borderValue=255,
            )

    return grayscale


def create_text_mask(grayscale: np.ndarray) -> np.ndarray:
    binary = cv2.adaptiveThreshold(
        grayscale,
        255,
        cv2.ADAPTIVE_THRESH_GAUSSIAN_C,
        cv2.THRESH_BINARY_INV,
        31,
        15,
    )

    height, width = binary.shape

    horizontal_kernel = cv2.getStructuringElement(
        cv2.MORPH_RECT,
        (
            max(15, width // 80),
            max(2, height // 500),
        ),
    )

    line_mask = cv2.morphologyEx(
        binary,
        cv2.MORPH_CLOSE,
        horizontal_kernel,
        iterations=1,
    )

    block_kernel = cv2.getStructuringElement(
        cv2.MORPH_RECT,
        (
            max(7, width // 180),
            max(7, height // 180),
        ),
    )

    return cv2.dilate(
        line_mask,
        block_kernel,
        iterations=1,
    )


def boxes_overlap_or_close(
    first: tuple[int, int, int, int],
    second: tuple[int, int, int, int],
    horizontal_gap: int,
    vertical_gap: int,
) -> bool:
    x1, y1, w1, h1 = first
    x2, y2, w2, h2 = second

    return (
        x1 <= x2 + w2 + horizontal_gap
        and x2 <= x1 + w1 + horizontal_gap
        and y1 <= y2 + h2 + vertical_gap
        and y2 <= y1 + h1 + vertical_gap
    )


def merge_boxes(
    boxes: list[tuple[int, int, int, int]],
    page_width: int,
    page_height: int,
) -> list[tuple[int, int, int, int]]:
    horizontal_gap = max(12, page_width // 100)
    vertical_gap = max(8, page_height // 180)

    remaining = boxes[:]
    merged: list[tuple[int, int, int, int]] = []

    while remaining:
        current = remaining.pop(0)
        changed = True

        while changed:
            changed = False
            pending = []

            for candidate in remaining:
                if boxes_overlap_or_close(
                    current,
                    candidate,
                    horizontal_gap,
                    vertical_gap,
                ):
                    left = min(current[0], candidate[0])
                    top = min(current[1], candidate[1])

                    right = max(
                        current[0] + current[2],
                        candidate[0] + candidate[2],
                    )

                    bottom = max(
                        current[1] + current[3],
                        candidate[1] + candidate[3],
                    )

                    current = (
                        left,
                        top,
                        right - left,
                        bottom - top,
                    )

                    changed = True
                else:
                    pending.append(candidate)

            remaining = pending

        merged.append(current)

    return merged


def detect_regions(
    grayscale: np.ndarray,
) -> list[tuple[int, int, int, int]]:
    mask = create_text_mask(grayscale)

    page_height, page_width = grayscale.shape
    page_area = page_width * page_height

    contours, _ = cv2.findContours(
        mask,
        cv2.RETR_EXTERNAL,
        cv2.CHAIN_APPROX_SIMPLE,
    )

    boxes: list[tuple[int, int, int, int]] = []

    for contour in contours:
        x, y, width, height = cv2.boundingRect(contour)

        area_ratio = (width * height) / page_area

        if width < MIN_BLOCK_WIDTH:
            continue

        if height < MIN_BLOCK_HEIGHT:
            continue

        if area_ratio < MIN_BLOCK_AREA_RATIO:
            continue

        if area_ratio > MAX_BLOCK_AREA_RATIO:
            continue

        boxes.append((x, y, width, height))

    boxes = merge_boxes(
        boxes,
        page_width,
        page_height,
    )

    return sorted(
        boxes,
        key=lambda box: (box[1], box[0]),
    )


def calculate_ink_density(
    grayscale: np.ndarray,
    box: tuple[int, int, int, int],
) -> float:
    x, y, width, height = box

    region = grayscale[
        y:y + height,
        x:x + width,
    ]

    if region.size == 0:
        return 0.0

    binary = cv2.threshold(
        region,
        0,
        255,
        cv2.THRESH_BINARY_INV + cv2.THRESH_OTSU,
    )[1]

    return round(
        float(np.count_nonzero(binary) / binary.size),
        4,
    )


def estimate_preliminary_role(
    box: tuple[int, int, int, int],
    page_width: int,
    page_height: int,
) -> str:
    x, y, width, height = box

    y_ratio = y / page_height
    width_ratio = width / page_width

    if y_ratio < 0.18:
        return "HEADER"

    if width_ratio > 0.70:
        return "BODY"

    return "TEXT_BLOCK"


def choose_psm(role: str) -> str:
    if role == "HEADER":
        return "6"

    if role == "TITLE":
        return "7"

    return "6"


def ocr_region(
    grayscale: np.ndarray,
    box: tuple[int, int, int, int],
    preliminary_role: str,
) -> str:
    if not TESSERACT_PATH.exists():
        return ""

    x, y, width, height = box
    page_height, page_width = grayscale.shape

    padding = 8

    left = max(0, x - padding)
    top = max(0, y - padding)
    right = min(page_width, x + width + padding)
    bottom = min(page_height, y + height + padding)

    crop = grayscale[top:bottom, left:right]

    if crop.size == 0:
        return ""

    crop = cv2.resize(
        crop,
        None,
        fx=1.5,
        fy=1.5,
        interpolation=cv2.INTER_CUBIC,
    )

    with TemporaryDirectory() as temp_directory:
        image_path = Path(temp_directory) / "region.png"

        cv2.imwrite(str(image_path), crop)

        result = subprocess.run(
            [
                str(TESSERACT_PATH),
                str(image_path),
                "stdout",
                "-l",
                OCR_LANGUAGE,
                "--psm",
                choose_psm(preliminary_role),
            ],
            capture_output=True,
            text=True,
            check=False,
        )

    if result.returncode != 0:
        return ""

    return re.sub(
        r"\s+",
        " ",
        result.stdout,
    ).strip()


def extract_decisive_keys(text: str) -> list[str]:
    normalized = text.lower()

    patterns = {
        "KONTOAUSZUG": r"\bkonto[- ]?auszug\b",
        "RECHNUNG": r"\brechnung\b",
        "BESCHEID": r"\bbescheid\b",
        "MAHNUNG": r"\bmahnung\b",
        "VERTRAG": r"\bvertrag\b",
        "ABRECHNUNG": r"\babrechnung\b",
        "BESTÄTIGUNG": r"\bbestätigung\b|\bbestaetigung\b",

        "1822DIREKT": r"\b1822direkt\b",
        "N26": r"\bn26\b|\bntsbdeb1",
        "FIDOR": r"\bfidor\b|\bfddodemm",
        "DKB": r"\bdeutsche kreditbank\b|\bdkb\b",
        "COMMERZBANK": r"\bcommerzbank\b|\bcobadeff",

        "IBAN": r"\biban\b",
        "BIC": r"\bbic\b",
        "KUNDENNUMMER": r"\bkundennummer\b",
        "RECHNUNGSNUMMER": r"\brechnungsnummer\b",
        "AKTENZEICHEN": r"\baktenzeichen\b",
        "VERTRAGSNUMMER": r"\bvertragsnummer\b",
    }

    return [
        key
        for key, pattern in patterns.items()
        if re.search(pattern, normalized)
    ]


def classify_block_role(
    text: str,
    keys: list[str],
    box: tuple[int, int, int, int],
    page_width: int,
    page_height: int,
) -> tuple[str, float, list[str]]:
    x, y, width, height = box

    y_ratio = y / page_height
    width_ratio = width / page_width
    height_ratio = height / page_height
    center_x = (x + width / 2) / page_width

    reasons: list[str] = []

    if TITLE_KEYS.intersection(keys):
        reasons.append("contains a decisive document-title key")

        if y_ratio < 0.45:
            reasons.append("located in the upper page region")
            return "TITLE", 0.96, reasons

        return "TITLE", 0.84, reasons

    if ISSUER_KEYS.intersection(keys) and y_ratio < 0.35:
        reasons.append("contains a known issuer key")
        reasons.append("located near the top of the page")

        return "ISSUER_OR_LOGO", 0.92, reasons

    if METADATA_KEYS.intersection(keys):
        reasons.append("contains stable document metadata")

        return "ADDRESS_OR_METADATA", 0.88, reasons

    if y_ratio > 0.88:
        reasons.append("located in the footer region")

        return "FOOTER", 0.88, reasons

    if (
        y_ratio < 0.15
        and width_ratio < 0.40
        and (center_x < 0.35 or center_x > 0.65)
    ):
        reasons.append("small corner block in header region")

        return "ISSUER_OR_LOGO", 0.68, reasons

    if width_ratio > 0.75 and height_ratio > 0.12:
        reasons.append(
            "large wide block consistent with a table or body section"
        )

        return "TABLE_OR_BODY", 0.76, reasons

    if y_ratio < 0.35 and width_ratio < 0.60:
        reasons.append("compact block in upper metadata region")

        return "ADDRESS_OR_METADATA", 0.60, reasons

    if width_ratio > 0.60:
        reasons.append("wide central content block")

        return "BODY", 0.64, reasons

    reasons.append(
        "no decisive title, issuer, or metadata key matched"
    )

    return "TEXT_BLOCK", 0.42, reasons


def probable_issuer_from_keys(keys: list[str]) -> str:
    mapping = {
        "1822DIREKT": "1822direkt",
        "N26": "N26",
        "FIDOR": "Fidor",
        "DKB": "DKB",
        "COMMERZBANK": "Commerzbank",
    }

    for key, issuer in mapping.items():
        if key in keys:
            return issuer

    return ""


def probable_document_type_from_keys(
    keys: list[str],
) -> str:
    mapping = {
        "KONTOAUSZUG": "Kontoauszug",
        "RECHNUNG": "Rechnung",
        "BESCHEID": "Bescheid",
        "MAHNUNG": "Mahnung",
        "VERTRAG": "Vertrag",
        "ABRECHNUNG": "Abrechnung",
        "BESTÄTIGUNG": "Bestätigung",
    }

    for key, document_type in mapping.items():
        if key in keys:
            return document_type

    return ""


def calculate_layout_confidence(
    blocks: list[LayoutBlock],
    probable_issuer: str,
    probable_document_type: str,
) -> tuple[float, list[str]]:
    score = 0.0
    reasons: list[str] = []

    if blocks:
        score += 0.20
        reasons.append("document regions were detected")

    title_blocks = [
        block
        for block in blocks
        if block.role == "TITLE"
    ]

    if title_blocks:
        score += 0.30
        reasons.append("a probable title region was identified")

    if probable_issuer:
        score += 0.25
        reasons.append("issuer decisive key was detected")

    if probable_document_type:
        score += 0.25
        reasons.append("document-type decisive key was detected")

    return round(min(score, 1.0), 2), reasons


def analyze_document_layout(
    pdf_path: Path,
) -> dict[str, Any]:
    pdf_path = pdf_path.expanduser().resolve()

    if not pdf_path.exists():
        raise FileNotFoundError(
            f"PDF does not exist: {pdf_path}"
        )

    if pdf_path.suffix.lower() != ".pdf":
        raise ValueError(
            f"Not a PDF: {pdf_path}"
        )

    original_image = render_first_page(pdf_path)
    grayscale = normalize_page(original_image)

    page_height, page_width = grayscale.shape
    boxes = detect_regions(grayscale)

    blocks: list[LayoutBlock] = []

    for index, box in enumerate(boxes, start=1):
        x, y, width, height = box

        preliminary_role = estimate_preliminary_role(
            box,
            page_width,
            page_height,
        )

        text = ocr_region(
            grayscale,
            box,
            preliminary_role,
        )

        keys = extract_decisive_keys(text)

        role, confidence, reasons = classify_block_role(
            text=text,
            keys=keys,
            box=box,
            page_width=page_width,
            page_height=page_height,
        )

        blocks.append(
            LayoutBlock(
                block_id=index,
                role=role,
                role_confidence=confidence,
                role_reasons=reasons,

                x=x,
                y=y,
                width=width,
                height=height,

                x_ratio=round(x / page_width, 4),
                y_ratio=round(y / page_height, 4),
                width_ratio=round(width / page_width, 4),
                height_ratio=round(height / page_height, 4),

                ink_density=calculate_ink_density(
                    grayscale,
                    box,
                ),

                ocr_text=text,
                decisive_keys=keys,
            )
        )

    all_keys = sorted({
        key
        for block in blocks
        for key in block.decisive_keys
    })

    probable_issuer = probable_issuer_from_keys(all_keys)

    probable_document_type = (
        probable_document_type_from_keys(all_keys)
    )

    title_blocks = [
        block
        for block in blocks
        if block.role == "TITLE"
    ]

    probable_title = ""

    if title_blocks:
        best_title = max(
            title_blocks,
            key=lambda block: block.role_confidence,
        )

        probable_title = best_title.ocr_text

    layout_confidence, confidence_reasons = (
        calculate_layout_confidence(
            blocks,
            probable_issuer,
            probable_document_type,
        )
    )

    record = LayoutRecord(
        file_path=str(pdf_path),

        page_width=page_width,
        page_height=page_height,
        page_ratio=round(page_width / page_height, 4),

        block_count=len(blocks),
        probable_issuer=probable_issuer,
        probable_document_type=probable_document_type,
        probable_title=probable_title,

        decisive_keys=all_keys,
        layout_confidence=layout_confidence,
        confidence_reasons=confidence_reasons,

        blocks=[
            asdict(block)
            for block in blocks
        ],
    )

    return asdict(record)