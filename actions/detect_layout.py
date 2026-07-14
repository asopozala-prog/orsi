from pathlib import Path

from shared.pdf_text import read_pdf_text


def detect_layout(pdf_path: Path, parsers):
    """
    Universal layout detector.

    Parameters
    ----------
    pdf_path : Path
    parsers : iterable of parser functions

    Returns
    -------
    dict | None
        Parsed metadata if one parser recognizes the layout.
    """

    text = read_pdf_text(pdf_path)

    for parser in parsers:
        result = parser(text)

        if result:
            return result

    return None