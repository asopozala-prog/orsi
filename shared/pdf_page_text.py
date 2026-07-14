"""Read complete PDF text page by page while preserving page boundaries."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from tempfile import TemporaryDirectory
import re
import subprocess


TESSERACT_PATH = Path("/opt/local/bin/tesseract")
OCR_LANGUAGE = "deu+eng"
MIN_EMBEDDED_TEXT_LENGTH = 50
OCR_RENDER_SCALE = 2
TESSERACT_PAGE_SEGMENTATION_MODE = "6"

TEXT_SOURCE_EMBEDDED = "embedded"
TEXT_SOURCE_OCR = "ocr"
TEXT_SOURCE_UNREADABLE = "unreadable"


@dataclass(frozen=True)
class PdfPageText:
    """Extracted text for one PDF page."""

    page_number: int
    text_source: str
    text: str


@dataclass(frozen=True)
class PdfTextDocument:
    """Page-preserving text for one PDF."""

    file_path: str
    page_count: int
    pages: list[PdfPageText]


def has_readable_embedded_text(text: str) -> bool:
    """Return whether embedded text has enough non-whitespace content."""
    non_whitespace = re.sub(
        r"\s+",
        "",
        text,
    )
    return len(non_whitespace) >= MIN_EMBEDDED_TEXT_LENGTH


def read_embedded_page_text(page) -> str:
    """Read embedded text from a pypdf page object."""
    try:
        return (page.extract_text() or "").strip()
    except Exception:
        return ""


def render_page_image(
    pdf_path: Path,
    page_index: int,
):
    """Render a full PDF page for OCR."""
    import pypdfium2 as pdfium
    from PIL import ImageOps

    document = pdfium.PdfDocument(str(pdf_path))
    page = document[page_index]
    image = page.render(
        scale=OCR_RENDER_SCALE,
    ).to_pil().convert("RGB")
    image = ImageOps.grayscale(image)
    return ImageOps.autocontrast(image)


def ocr_page(
    pdf_path: Path,
    page_index: int,
) -> str:
    """OCR one full PDF page using the existing project OCR settings."""
    if not TESSERACT_PATH.exists():
        return ""

    try:
        image = render_page_image(
            pdf_path,
            page_index,
        )

        with TemporaryDirectory() as temporary_directory:
            image_path = (
                Path(temporary_directory)
                / f"page_{page_index + 1}.png"
            )
            image.save(image_path)

            result = subprocess.run(
                [
                    str(TESSERACT_PATH),
                    str(image_path),
                    "stdout",
                    "-l",
                    OCR_LANGUAGE,
                    "--psm",
                    TESSERACT_PAGE_SEGMENTATION_MODE,
                ],
                capture_output=True,
                text=True,
                check=False,
            )

        if result.returncode != 0:
            return ""

        return result.stdout.strip()

    except Exception:
        return ""


def read_pdf_pages(
    pdf_path: Path,
) -> PdfTextDocument:
    """Read all PDF pages using embedded text with OCR fallback per page."""
    from pypdf import PdfReader

    pdf_path = pdf_path.expanduser().resolve()

    if not pdf_path.exists():
        raise FileNotFoundError(
            f"PDF does not exist: {pdf_path}"
        )

    if pdf_path.suffix.lower() != ".pdf":
        raise ValueError(
            f"Not a PDF: {pdf_path}"
        )

    reader = PdfReader(str(pdf_path))
    pages: list[PdfPageText] = []

    for page_index, page in enumerate(reader.pages):
        embedded_text = read_embedded_page_text(page)

        if has_readable_embedded_text(embedded_text):
            pages.append(
                PdfPageText(
                    page_number=page_index + 1,
                    text_source=TEXT_SOURCE_EMBEDDED,
                    text=embedded_text,
                )
            )
            continue

        ocr_text = ocr_page(
            pdf_path,
            page_index,
        )

        if ocr_text.strip():
            pages.append(
                PdfPageText(
                    page_number=page_index + 1,
                    text_source=TEXT_SOURCE_OCR,
                    text=ocr_text,
                )
            )
        else:
            pages.append(
                PdfPageText(
                    page_number=page_index + 1,
                    text_source=TEXT_SOURCE_UNREADABLE,
                    text="",
                )
            )

    return PdfTextDocument(
        file_path=str(pdf_path),
        page_count=len(reader.pages),
        pages=pages,
    )
