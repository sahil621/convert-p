import io

import pytest

from app.parsers import EmptyDocumentError, UnsupportedFileTypeError, extract_text


class TestTxtExtraction:
    def test_happy_path(self):
        assert extract_text("notes.txt", b"Hello world") == "Hello world"

    def test_strips_surrounding_whitespace(self):
        assert extract_text("notes.txt", b"\n\n  Hello world  \n\n") == "Hello world"

    def test_latin1_fallback_does_not_crash(self):
        # bytes that aren't valid utf-8/utf-16 but are valid latin-1
        content = "café".encode("latin-1")
        result = extract_text("notes.txt", content)
        assert "caf" in result

    def test_empty_txt_raises(self):
        with pytest.raises(EmptyDocumentError):
            extract_text("empty.txt", b"")

    def test_whitespace_only_txt_raises(self):
        with pytest.raises(EmptyDocumentError):
            extract_text("empty.txt", b"   \n\t  ")


class TestDocxExtraction:
    def _make_docx_bytes(self, paragraphs: list[str]) -> bytes:
        import docx

        document = docx.Document()
        for p in paragraphs:
            document.add_paragraph(p)
        buf = io.BytesIO()
        document.save(buf)
        return buf.getvalue()

    def test_happy_path(self):
        content = self._make_docx_bytes(["First paragraph", "Second paragraph"])
        text = extract_text("doc.docx", content)
        assert "First paragraph" in text
        assert "Second paragraph" in text

    def test_empty_docx_raises(self):
        content = self._make_docx_bytes([])
        with pytest.raises(EmptyDocumentError):
            extract_text("doc.docx", content)


class TestPdfExtraction:
    def _make_pdf_bytes_with_text(self, text: str) -> bytes:
        reportlab = pytest.importorskip(
            "reportlab", reason="reportlab not installed; only needed to generate test PDFs"
        )
        from reportlab.pdfgen import canvas

        buf = io.BytesIO()
        c = canvas.Canvas(buf)
        c.drawString(100, 750, text)
        c.save()
        return buf.getvalue()

    def test_happy_path(self):
        content = self._make_pdf_bytes_with_text("Hello from PDF")
        text = extract_text("doc.pdf", content)
        assert "Hello from PDF" in text

    def test_blank_pdf_raises_empty_document_error(self):
        reportlab = pytest.importorskip("reportlab")
        from reportlab.pdfgen import canvas

        buf = io.BytesIO()
        c = canvas.Canvas(buf)
        c.showPage()
        c.save()
        with pytest.raises(EmptyDocumentError):
            extract_text("blank.pdf", buf.getvalue())


class TestUnsupportedTypes:
    @pytest.mark.parametrize("filename", ["file.xyz", "file.png", "file", "file.doc"])
    def test_unsupported_extension_raises(self, filename):
        with pytest.raises(UnsupportedFileTypeError):
            extract_text(filename, b"some content")

    def test_extension_matching_is_case_insensitive(self):
        # .TXT should behave the same as .txt
        assert extract_text("notes.TXT", b"Hello") == "Hello"
