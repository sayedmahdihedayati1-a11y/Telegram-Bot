"""File text extraction for PDF, DOCX, and plain text files."""
import io
import logging

logger = logging.getLogger(__name__)

MAX_TEXT_LENGTH = 6000  # chars sent to AI — keeps tokens reasonable
SUPPORTED_EXTENSIONS = {".pdf", ".docx", ".doc", ".txt", ".md", ".csv"}


def is_supported(filename: str) -> bool:
    from pathlib import Path
    return Path(filename).suffix.lower() in SUPPORTED_EXTENSIONS


def extract_text(file_bytes: bytes, filename: str) -> str | None:
    """
    Extract readable text from a file.
    Returns the text (truncated to MAX_TEXT_LENGTH) or None if unsupported/failed.
    """
    from pathlib import Path
    ext = Path(filename).suffix.lower()

    if ext == ".pdf":
        return _extract_pdf(file_bytes)
    elif ext in (".docx", ".doc"):
        return _extract_docx(file_bytes)
    elif ext in (".txt", ".md", ".csv"):
        return _extract_plain(file_bytes)
    else:
        return None


def _extract_pdf(data: bytes) -> str | None:
    try:
        import fitz  # PyMuPDF
        doc = fitz.open(stream=data, filetype="pdf")
        pages_text = []
        for page in doc:
            pages_text.append(page.get_text())
            if sum(len(t) for t in pages_text) >= MAX_TEXT_LENGTH:
                break
        doc.close()
        text = "\n".join(pages_text).strip()
        return text[:MAX_TEXT_LENGTH] if text else None
    except Exception as e:
        logger.error("PDF extraction error: %s", e)
        return None


def _extract_docx(data: bytes) -> str | None:
    try:
        from docx import Document
        doc = Document(io.BytesIO(data))
        paragraphs = [p.text.strip() for p in doc.paragraphs if p.text.strip()]
        text = "\n".join(paragraphs)
        return text[:MAX_TEXT_LENGTH] if text else None
    except Exception as e:
        logger.error("DOCX extraction error: %s", e)
        return None


def _extract_plain(data: bytes) -> str | None:
    try:
        text = data.decode("utf-8", errors="replace").strip()
        return text[:MAX_TEXT_LENGTH] if text else None
    except Exception as e:
        logger.error("Plain text extraction error: %s", e)
        return None
