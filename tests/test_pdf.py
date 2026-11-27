import io

import pytest
from pypdf import PdfWriter
from pypdf.generic import DecodedStreamObject, DictionaryObject, NameObject

from jfinder.extract.pdf import NoTextLayer, pdf_text


def _pdf_with_text(text: str) -> bytes:
    writer = PdfWriter()
    page = writer.add_blank_page(width=612, height=792)
    font = DictionaryObject(
        {
            NameObject("/Type"): NameObject("/Font"),
            NameObject("/Subtype"): NameObject("/Type1"),
            NameObject("/BaseFont"): NameObject("/Helvetica"),
        }
    )
    page[NameObject("/Resources")] = DictionaryObject(
        {NameObject("/Font"): DictionaryObject({NameObject("/F1"): writer._add_object(font)})}
    )
    stream = DecodedStreamObject()
    stream.set_data(f"BT /F1 12 Tf 72 720 Td ({text}) Tj ET".encode("latin-1"))
    page[NameObject("/Contents")] = writer._add_object(stream)

    buf = io.BytesIO()
    writer.write(buf)
    return buf.getvalue()


def test_reads_a_pdf_with_a_text_layer():
    assert "Hello JFinder resume" in pdf_text(_pdf_with_text("Hello JFinder resume"))


def test_blank_pdf_is_a_no_text_layer_error():
    writer = PdfWriter()
    writer.add_blank_page(width=612, height=792)
    buf = io.BytesIO()
    writer.write(buf)
    with pytest.raises(NoTextLayer):
        pdf_text(buf.getvalue())


def test_garbage_bytes_are_a_no_text_layer_error():
    with pytest.raises(NoTextLayer):
        pdf_text(b"%PDF-1.4 scanned-image-only")
