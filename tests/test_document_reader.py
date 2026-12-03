"""Testy odczytu treści dokumentów przekazanych do analizy CV."""

import unittest
from io import BytesIO
from types import SimpleNamespace
from unittest.mock import patch

from docx import Document

from job_assistant.services.document_reader import (
    MAX_EXTRACTED_CHARACTERS,
    MAX_UPLOAD_SIZE_BYTES,
    DocumentReadError,
    read_uploaded_document,
)


class DocumentReaderTests(unittest.TestCase):
    def test_reads_text_from_pdf(self):
        fake_reader = SimpleNamespace(
            is_encrypted=False,
            pages=[SimpleNamespace(extract_text=lambda: "CV z PDF")],
        )
        with patch(
            "job_assistant.services.document_reader.PdfReader",
            return_value=fake_reader,
        ):
            document = read_uploaded_document("cv.pdf", b"fake pdf")

        self.assertEqual(document.text, "CV z PDF")
        self.assertFalse(document.truncated)

    def test_reads_paragraphs_and_tables_from_docx(self):
        word_document = Document()
        word_document.sections[0].header.paragraphs[0].text = "Anna Nowak"
        word_document.add_paragraph("Doświadczenie zawodowe")
        table = word_document.add_table(rows=1, cols=2)
        table.cell(0, 0).text = "Python"
        table.cell(0, 1).text = "5 lat"
        word_document.add_paragraph("Wykształcenie")
        word_document.sections[0].footer.paragraphs[0].text = "Kontakt"
        buffer = BytesIO()
        word_document.save(buffer)

        document = read_uploaded_document("cv.docx", buffer.getvalue())

        self.assertEqual(
            document.text.splitlines(),
            [
                "Anna Nowak",
                "Doświadczenie zawodowe",
                "Python | 5 lat",
                "Wykształcenie",
                "Kontakt",
            ],
        )

    def test_rejects_legacy_doc_and_empty_uploads(self):
        with self.assertRaises(DocumentReadError):
            read_uploaded_document("cv.doc", b"document")
        with self.assertRaises(DocumentReadError):
            read_uploaded_document("cv.pdf", b"")
        with self.assertRaisesRegex(DocumentReadError, "Nie udało się odczytać"):
            read_uploaded_document("broken.docx", b"not a Word document")

    def test_rejects_encrypted_pdf_and_pdf_without_extractable_text(self):
        encrypted_reader = SimpleNamespace(is_encrypted=True, pages=[])
        with patch(
            "job_assistant.services.document_reader.PdfReader",
            return_value=encrypted_reader,
        ):
            with self.assertRaisesRegex(DocumentReadError, "zabezpieczony hasłem"):
                read_uploaded_document("cv.pdf", b"fake pdf")

        empty_reader = SimpleNamespace(
            is_encrypted=False,
            pages=[SimpleNamespace(extract_text=lambda: None)],
        )
        with patch(
            "job_assistant.services.document_reader.PdfReader",
            return_value=empty_reader,
        ):
            with self.assertRaisesRegex(DocumentReadError, "Skanowane pliki PDF"):
                read_uploaded_document("scan.pdf", b"fake pdf")

    def test_limits_file_size_and_extracted_text_length(self):
        with self.assertRaisesRegex(DocumentReadError, "10 MB"):
            read_uploaded_document("large.docx", b"x" * (MAX_UPLOAD_SIZE_BYTES + 1))

        fake_reader = SimpleNamespace(
            is_encrypted=False,
            pages=[
                SimpleNamespace(
                    extract_text=lambda: "x" * (MAX_EXTRACTED_CHARACTERS + 5)
                )
            ],
        )
        with patch(
            "job_assistant.services.document_reader.PdfReader",
            return_value=fake_reader,
        ):
            document = read_uploaded_document("long.pdf", b"fake pdf")

        self.assertEqual(len(document.text), MAX_EXTRACTED_CHARACTERS)
        self.assertTrue(document.truncated)


if __name__ == "__main__":
    unittest.main()
