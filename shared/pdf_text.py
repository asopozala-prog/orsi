from pathlib import Path
from pypdf import PdfReader


def read_pdf_text(pdf_path: Path, max_pages: int = 2) -> str:
    try:
        reader = PdfReader(str(pdf_path))
        return "\n".join(page.extract_text() or "" for page in reader.pages[:max_pages])
    except Exception:
        return ""