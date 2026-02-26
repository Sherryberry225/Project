import re
import zipfile
from io import BytesIO


def parse_resume_bytes(content: bytes, filename: str) -> tuple[str, str]:
    lowered = filename.lower()
    if lowered.endswith(".txt"):
        return _normalize_text(content.decode("utf-8", errors="ignore")), "txt"
    if lowered.endswith(".docx"):
        return _parse_docx(content), "docx"
    if lowered.endswith(".pdf"):
        return _parse_pdf(content), "pdf"
    raise ValueError("Unsupported resume format. Use PDF, DOCX, or TXT.")


def _parse_docx(content: bytes) -> str:
    with zipfile.ZipFile(BytesIO(content)) as zf:
        with zf.open("word/document.xml") as f:
            xml = f.read().decode("utf-8", errors="ignore")
    text = re.sub(r"<w:p[^>]*>", "\n", xml)
    text = re.sub(r"<[^>]+>", "", text)
    return _normalize_text(text)


def _parse_pdf(content: bytes) -> str:
    try:
        from pypdf import PdfReader
    except Exception as exc:  # pragma: no cover
        raise ValueError("PDF parser dependency missing. Install pypdf.") from exc

    reader = PdfReader(BytesIO(content))
    chunks: list[str] = []
    for page in reader.pages:
        chunks.append(page.extract_text() or "")
    return _normalize_text("\n".join(chunks))


def _normalize_text(value: str) -> str:
    return re.sub(r"\s+", " ", value).strip()
