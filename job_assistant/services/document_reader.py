"""Odczytuje tekst z dokumentów PDF i DOCX przesłanych przez użytkownika."""

from collections.abc import Iterable
from dataclasses import dataclass
from io import BytesIO
from pathlib import Path

from docx import Document
from docx.table import Table
from docx.text.paragraph import Paragraph
from pypdf import PdfReader


MAX_UPLOAD_SIZE_BYTES = 10 * 1024 * 1024
MAX_EXTRACTED_CHARACTERS = 24_000


class DocumentReadError(ValueError):
    """Sygnalizuje, że przesłany dokument jest nieprawidłowy lub pusty."""


@dataclass(frozen=True)
class ExtractedDocument:
    """Przechowuje wyodrębniony tekst i informację o jego skróceniu."""

    text: str
    truncated: bool = False


def read_uploaded_document(filename: str, file_data: bytes) -> ExtractedDocument:
    """Wyodrębnia tekst z pliku PDF albo DOCX, bez zapisywania go na dysku."""
    suffix = Path(filename).suffix.lower()
    if suffix not in {".pdf", ".docx"}:
        raise DocumentReadError("Obsługiwane formaty plików to PDF i DOCX.")
    if not file_data:
        raise DocumentReadError("Przesłany plik jest pusty.")
    if len(file_data) > MAX_UPLOAD_SIZE_BYTES:
        raise DocumentReadError("Plik przekracza limit 10 MB.")

    try:
        if suffix == ".pdf":
            text = _read_pdf(file_data)
        else:
            text = _read_docx(file_data)
    except DocumentReadError:
        raise
    except Exception as exc:
        raise DocumentReadError(
            "Nie udało się odczytać pliku. Sprawdź, czy dokument jest poprawny "
            "i nie jest zabezpieczony hasłem."
        ) from exc

    text = text.strip()
    if not text:
        raise DocumentReadError(
            "Nie znaleziono tekstu w dokumencie. Skanowane pliki PDF nie są "
            "obsługiwane; wgraj PDF z tekstem albo DOCX."
        )

    truncated = len(text) > MAX_EXTRACTED_CHARACTERS
    if truncated:
        text = text[:MAX_EXTRACTED_CHARACTERS]
    return ExtractedDocument(text=text, truncated=truncated)


def _read_pdf(file_data: bytes) -> str:
    reader = PdfReader(BytesIO(file_data))
    if reader.is_encrypted:
        raise DocumentReadError("Plik PDF jest zabezpieczony hasłem.")
    return "\n\n".join(page.extract_text() or "" for page in reader.pages)


def _read_docx(file_data: bytes) -> str:
    document = Document(BytesIO(file_data))
    parts = []
    for section in document.sections:
        parts.extend(_block_texts(section.header.iter_inner_content()))
    parts.extend(_block_texts(document.iter_inner_content()))
    for section in document.sections:
        parts.extend(_block_texts(section.footer.iter_inner_content()))
    return "\n".join(parts)


def _block_texts(blocks: Iterable[Paragraph | Table]) -> list[str]:
    """Zachowuje kolejność akapitów i tabel w danej części dokumentu."""
    parts = []
    for block in blocks:
        if isinstance(block, Paragraph):
            if block.text.strip():
                parts.append(block.text)
            continue
        for row in block.rows:
            cells = [cell.text.strip() for cell in row.cells if cell.text.strip()]
            if cells:
                parts.append(" | ".join(cells))
    return parts
