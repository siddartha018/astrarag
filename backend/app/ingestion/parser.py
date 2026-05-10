"""
Document parsers — extract text from PDF, TXT, and Markdown files.
"""

import io
import logging
from typing import Optional

logger = logging.getLogger(__name__)


def parse_pdf(file_bytes: bytes) -> str:
    """
    Extract text content from a PDF file.

    Uses pdfplumber for reliable text extraction.
    """
    try:
        import pdfplumber

        text_parts = []
        with pdfplumber.open(io.BytesIO(file_bytes)) as pdf:
            for page in pdf.pages:
                page_text = page.extract_text()
                if page_text:
                    text_parts.append(page_text)

        full_text = "\n\n".join(text_parts)
        logger.info(f"Parsed PDF: {len(full_text)} characters from {len(text_parts)} pages")
        return full_text

    except Exception as e:
        logger.error(f"PDF parsing failed: {e}")
        raise ValueError(f"Failed to parse PDF: {e}")


def parse_txt(file_bytes: bytes) -> str:
    """Extract text from a plain text file."""
    try:
        return file_bytes.decode("utf-8")
    except UnicodeDecodeError:
        return file_bytes.decode("latin-1")


def parse_markdown(file_bytes: bytes) -> str:
    """
    Extract text from a Markdown file.

    Keeps markdown formatting as it provides useful
    structural information for chunking.
    """
    try:
        return file_bytes.decode("utf-8")
    except UnicodeDecodeError:
        return file_bytes.decode("latin-1")


def parse_file(file_bytes: bytes, file_type: str) -> str:
    """
    Route file to the appropriate parser based on file type.

    Args:
        file_bytes: Raw file bytes.
        file_type: One of 'pdf', 'txt', 'md'.

    Returns:
        Extracted text content.

    Raises:
        ValueError: If file type is unsupported.
    """
    parsers = {
        "pdf": parse_pdf,
        "txt": parse_txt,
        "md": parse_markdown,
        "markdown": parse_markdown,
    }

    parser = parsers.get(file_type.lower())
    if parser is None:
        raise ValueError(f"Unsupported file type: {file_type}")

    return parser(file_bytes)
