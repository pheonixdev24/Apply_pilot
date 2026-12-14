import io

import fitz
from docx import Document


class ExtractionFailed(Exception):
    pass


def extract_pdf_text(content: bytes) -> str:
    try:
        with fitz.open(stream=content, filetype="pdf") as document:
            return "\n".join(page.get_text() for page in document).strip()
    except Exception as error:
        raise ExtractionFailed("Could not read this PDF. It may be damaged or password protected.") from error


def extract_docx_text(content: bytes) -> str:
    try:
        document = Document(io.BytesIO(content))
    except Exception as error:
        raise ExtractionFailed("Could not read this DOCX file. It may be damaged.") from error
    lines = [paragraph.text for paragraph in document.paragraphs]
    for table in document.tables:
        for row in table.rows:
            cells = [cell.text.strip() for cell in row.cells if cell.text.strip()]
            if cells:
                lines.append(" | ".join(cells))
    return "\n".join(lines).strip()


def extract_text(file_type: str, content: bytes) -> str:
    if file_type == "pdf":
        return extract_pdf_text(content)
    if file_type == "docx":
        return extract_docx_text(content)
    raise ExtractionFailed("Unsupported file type.")
