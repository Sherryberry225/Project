from io import BytesIO
from zipfile import ZipFile

from app.services.resume_parser import parse_resume_bytes


def test_parse_txt_resume() -> None:
    text, source_type = parse_resume_bytes(b"SQL Python Analytics", "resume.txt")
    assert source_type == "txt"
    assert "SQL Python Analytics" in text


def test_parse_docx_resume_minimal_zip() -> None:
    buf = BytesIO()
    with ZipFile(buf, "w") as zf:
        zf.writestr("word/document.xml", "<w:document><w:body><w:p>Data Analyst SQL</w:p></w:body></w:document>")
    text, source_type = parse_resume_bytes(buf.getvalue(), "resume.docx")
    assert source_type == "docx"
    assert "Data Analyst SQL" in text
