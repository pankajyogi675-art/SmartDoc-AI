
from io import BytesIO
from typing import List

import tiktoken
from pypdf import PdfReader
from docx import Document


tokenizer = tiktoken.get_encoding("cl100k_base")


def extract_text_from_pdf(pdf_bytes: bytes) -> str:
    """Extract text from an uploaded PDF."""

    pdf_file = BytesIO(pdf_bytes)
    reader = PdfReader(pdf_file)

    if reader.is_encrypted:
        raise ValueError("Encrypted PDFs are not supported.")

    extracted_pages = []

    for page_number, page in enumerate(reader.pages, start=1):
        text = page.extract_text() or ""

        if text.strip():
            extracted_pages.append(
                f"[Page {page_number}]\n{text}"
            )

    full_text = "\n\n".join(extracted_pages)

    if not full_text.strip():
        raise ValueError("No readable text found in this PDF.")

    return full_text


def extract_text_from_docx(docx_bytes: bytes) -> str:
    """Extract text from a Word document."""

    document = Document(BytesIO(docx_bytes))

    extracted = []

    for paragraph in document.paragraphs:
        if paragraph.text.strip():
            extracted.append(paragraph.text)

    for table in document.tables:
        for row in table.rows:
            cells = [
                cell.text.strip()
                for cell in row.cells
            ]
            extracted.append(" | ".join(cells))

    full_text = "\n\n".join(extracted)

    if not full_text.strip():
        raise ValueError("No readable text found in this DOCX.")

    return full_text


def count_tokens(text: str) -> int:
    """Count approximate tokens."""

    return len(tokenizer.encode(text))


def chunk_text(
    text: str,
    chunk_size: int = 1000,
    overlap: int = 120
) -> List[str]:
    """Split text into overlapping token chunks."""

    if chunk_size < 1:
        raise ValueError("chunk_size must be positive.")

    if overlap < 0 or overlap >= chunk_size:
        raise ValueError(
            "Overlap must be smaller than chunk_size."
        )

    tokens = tokenizer.encode(text)

    if not tokens:
        return []

    chunks = []
    start = 0

    while start < len(tokens):
        end = min(start + chunk_size, len(tokens))

        chunk = tokenizer.decode(tokens[start:end])

        if chunk.strip():
            chunks.append(chunk)

        if end == len(tokens):
            break

        start = end - overlap

    return chunks
