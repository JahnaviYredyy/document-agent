
import pytest
from pypdf import PdfWriter

from document_agent.pdf_reader import PDFReader


def create_blank_pdf(file_path):
    writer = PdfWriter()

    writer.add_blank_page(width=300, height=300)
    writer.add_blank_page(width=300, height=300)

    with open(file_path, "wb") as file:
        writer.write(file)


def create_text_pdf(file_path):
    writer = PdfWriter()
    page = writer.add_blank_page(width=300, height=300)

    # Add text using a PDF text content stream.
    from pypdf.generic import DecodedStreamObject, NameObject

    content = b"BT /F1 12 Tf 50 200 Td (Hello PDF) Tj ET"
    stream = DecodedStreamObject()
    stream.set_data(content)

    page[NameObject("/Contents")] = writer._add_object(stream)

    with open(file_path, "wb") as file:
        writer.write(file)


def test_read_pdf_page_count(tmp_path):
    pdf_file = tmp_path / "sample.pdf"
    create_blank_pdf(pdf_file)

    reader = PDFReader()
    result = reader.read(pdf_file)

    assert result["page_count"] == 2


def test_blank_pdf_pages_are_detected(tmp_path):
    pdf_file = tmp_path / "blank.pdf"
    create_blank_pdf(pdf_file)

    reader = PDFReader()
    result = reader.read(pdf_file)

    assert result["empty_pages"] == [1, 2]

    for page in result["pages"]:
        assert page["has_text"] is False
        assert page["text"] == ""


def test_corrupt_pdf_raises_error(tmp_path):
    pdf_file = tmp_path / "corrupt.pdf"

    pdf_file.write_text(
        "This is not a valid PDF",
        encoding="utf-8",
    )

    reader = PDFReader()

    with pytest.raises(Exception):
        reader.read(pdf_file)


def test_encrypted_pdf_raises_error(tmp_path):
    pdf_file = tmp_path / "encrypted.pdf"

    writer = PdfWriter()
    writer.add_blank_page(width=300, height=300)
    writer.encrypt("test-password")

    with open(pdf_file, "wb") as file:
        writer.write(file)

    reader = PDFReader()

    with pytest.raises(
        ValueError,
        match="PDF is encrypted and cannot be read",
    ):
        reader.read(pdf_file)


def test_pdf_page_information(tmp_path):
    pdf_file = tmp_path / "sample.pdf"
    create_blank_pdf(pdf_file)

    reader = PDFReader()
    result = reader.read(pdf_file)

    page = result["pages"][0]

    assert page["page_number"] == 1
    assert page["text"] == ""
    assert page["has_text"] is False
    assert page["has_images"] is False
    assert page["image_count"] == 0
