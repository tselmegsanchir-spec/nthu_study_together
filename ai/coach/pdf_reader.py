"""Read a PDF (or plain text) page by page and chunk it. Page number is kept as metadata."""
import re
from dataclasses import dataclass

@dataclass
class Chunk:
    page: int
    text: str

def norm(s: str) -> str:
    return re.sub(r"\s+", " ", s).strip()

def read_pdf_pages(path: str):
    from pypdf import PdfReader
    r = PdfReader(path)
    return [(i + 1, norm(p.extract_text() or "")) for i, p in enumerate(r.pages)]

def read_text_pages(text: str, page_marker: str = "\f"):
    parts = text.split(page_marker)
    return [(i + 1, norm(p)) for i, p in enumerate(parts) if norm(p)]

def chunk_pages(pages, max_chars: int = 600):
    """One page -> one or more chunks (split on sentence ends), each keeps its page number."""
    out = []
    for page, text in pages:
        if not text:
            continue
        sents = re.split(r"(?<=[.!?。！？])\s*", text)
        cur = ""
        for s in sents:
            if cur and len(cur) + len(s) > max_chars:
                out.append(Chunk(page, cur.strip())); cur = ""
            cur += s + " "
        if cur.strip():
            out.append(Chunk(page, cur.strip()))
    return out
