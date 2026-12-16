"""Focused tests for local PDF generation and text extraction."""

import unittest
from io import BytesIO

from pypdf import PdfReader, PdfWriter

from pdf_generator import PDFGenerationError, create_pdf
from pdf_reader import (
    PDFChunk,
    PDFPage,
    PDFReaderError,
    chunk_pdf_pages,
    extract_pdf_pages,
    find_relevant_chunks,
)


class PDFGeneratorTests(unittest.TestCase):
    def test_creates_unicode_multi_page_pdf_with_page_numbers(self):
        content = "# Afaan Oromoo\n\nUnicode characters: ă and é.\n\n" + (
            "A readable paragraph for pagination. " * 1200
        )
        pdf = create_pdf("Local study notes", content)
        reader = PdfReader(BytesIO(pdf))

        self.assertGreater(len(reader.pages), 1)
        self.assertIn("Page 1", reader.pages[0].extract_text())
        self.assertIn("ă", reader.pages[0].extract_text())
        self.assertIn("é", reader.pages[0].extract_text())

    def test_rejects_empty_title_or_content(self):
        with self.assertRaises(PDFGenerationError):
            create_pdf(" ", "Document text")
        with self.assertRaises(PDFGenerationError):
            create_pdf("Title", " ")

    def test_preserves_numbered_list_markers(self):
        pdf = create_pdf("Steps", "1. First step\n2. Second step")
        text = PdfReader(BytesIO(pdf)).pages[0].extract_text()

        self.assertIn("1.", text)
        self.assertIn("2.", text)


class PDFReaderTests(unittest.TestCase):
    def setUp(self):
        self.pdf = create_pdf(
            "Test document",
            "# Topic\n\nThe local assistant uses a careful model for study notes.",
        )

    def test_extracts_pages_and_chunks_with_page_references(self):
        pages = extract_pdf_pages(self.pdf, "notes.pdf")
        chunks = chunk_pdf_pages(pages, max_chars=80)

        self.assertTrue(pages[0].text)
        self.assertTrue(chunks)
        self.assertTrue(all(1 in chunk.page_numbers for chunk in chunks))

    def test_rejects_corrupt_or_non_pdf_uploads(self):
        with self.assertRaises(PDFReaderError):
            extract_pdf_pages(b"not a PDF", "notes.pdf")
        with self.assertRaises(PDFReaderError):
            extract_pdf_pages(self.pdf, "notes.txt")
        with self.assertRaises(PDFReaderError):
            extract_pdf_pages(b"%PDF-1.4\nnot a valid document", "broken.pdf")

    def test_reports_pdf_with_no_extractable_text(self):
        output = BytesIO()
        writer = PdfWriter()
        writer.add_blank_page(width=200, height=200)
        writer.write(output)

        with self.assertRaisesRegex(PDFReaderError, "No selectable text|barruun hin argamne"):
            extract_pdf_pages(output.getvalue(), "blank.pdf")

    def test_selects_relevant_chunks_for_document_question(self):
        chunks = [
            PDFChunk((1,), "The assistant uses a local model to create study notes."),
            PDFChunk((2,), "The garden contains flowers and trees."),
        ]

        selected = find_relevant_chunks(chunks, "How are study notes created?")

        self.assertEqual(selected, [chunks[0]])

    def test_splits_oversized_page_into_bounded_chunks(self):
        chunks = chunk_pdf_pages([PDFPage(3, "word " * 120)], max_chars=60)

        self.assertGreater(len(chunks), 1)
        self.assertTrue(all(3 in chunk.page_numbers for chunk in chunks))
        self.assertTrue(all(len(chunk.text) <= 60 for chunk in chunks))


if __name__ == "__main__":
    unittest.main()
