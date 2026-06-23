"""
document_parser.py — Multi-format document text extraction.

Supports: PDF (.pdf), Word (.docx), Plain text (.txt)
Returns raw extracted string ready for chunking.
"""

from __future__ import annotations
import io
import logging
from typing import BinaryIO

logger = logging.getLogger(__name__)


# ─── Format-specific readers ──────────────────────────────────────────────────

def read_pdf(file: BinaryIO) -> str:
    """Extract text from a PDF file object."""
    try:
        from pypdf import PdfReader
        reader = PdfReader(file)
        pages = []
        for i, page in enumerate(reader.pages):
            text = page.extract_text()
            if text:
                pages.append(f"[Page {i+1}]\n{text}")
        return "\n\n".join(pages)
    except Exception as e:
        logger.error("PDF extraction error: %s", e)
        return ""


def read_docx(file: BinaryIO) -> str:
    """Extract text from a Word .docx file object."""
    try:
        from docx import Document
        doc = Document(file)
        parts = []
        for para in doc.paragraphs:
            if para.text.strip():
                parts.append(para.text.strip())
        # Also extract tables
        for table in doc.tables:
            for row in table.rows:
                row_text = " | ".join(cell.text.strip() for cell in row.cells)
                if row_text.strip():
                    parts.append(row_text)
        return "\n".join(parts)
    except Exception as e:
        logger.error("DOCX extraction error: %s", e)
        return ""


def read_txt(file: BinaryIO) -> str:
    """Read a plain text file, trying UTF-8 then latin-1."""
    try:
        raw = file.read()
        try:
            return raw.decode("utf-8")
        except UnicodeDecodeError:
            return raw.decode("latin-1")
    except Exception as e:
        logger.error("TXT read error: %s", e)
        return ""


# ─── Dispatcher ───────────────────────────────────────────────────────────────

def extract_text(uploaded_file) -> str:
    """
    Dispatch to the correct reader based on file extension.
    `uploaded_file` is a Streamlit UploadedFile object.
    Returns the extracted text string.
    """
    name = uploaded_file.name.lower()

    # Streamlit UploadedFile is already seekable; wrap in BytesIO to be safe
    content = io.BytesIO(uploaded_file.read())

    if name.endswith(".pdf"):
        return read_pdf(content)
    elif name.endswith(".docx"):
        return read_docx(content)
    elif name.endswith(".txt"):
        return read_txt(content)
    else:
        logger.warning("Unsupported file type: %s", name)
        return ""


def word_count(text: str) -> int:
    return len(text.split()) if text else 0


def char_count(text: str) -> int:
    return len(text) if text else 0
