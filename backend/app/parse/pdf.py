"""PDF 文本抽取（pypdf）。扫描版 PDF 走 OCR 层。"""
from __future__ import annotations

from pypdf import PdfReader


def extract_text(path: str) -> str:
    reader = PdfReader(path)
    parts: list[str] = []
    for page in reader.pages:
        parts.append(page.extract_text() or "")
    return "\n".join(parts)
