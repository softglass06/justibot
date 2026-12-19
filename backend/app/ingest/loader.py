"""只接收可读文本，不将空白扫描件或二进制文件静默归案。"""
from pathlib import Path

from ..parse.pdf import extract_text

MAX_SIZE = 10 * 1024 * 1024
MAX_TEXT = 300_000
EXTS = {".pdf", ".txt", ".md", ".csv"}


def load_document(path: str) -> str:
    p = Path(path)
    if p.stat().st_size > MAX_SIZE:
        raise ValueError("单份文书不能超过 10 MB")
    if p.suffix.lower() not in EXTS:
        raise ValueError("仅接受文字版 PDF、TXT、MD、CSV。图片请先做文字识别。")
    if p.suffix.lower() == ".pdf":
        try:
            text = extract_text(path)
        except Exception as exc:
            raise ValueError("无法读取 PDF，请检查文件、密码或扫描页") from exc
    else:
        try:
            text = p.read_text(encoding="utf-8-sig")
        except UnicodeDecodeError:
            try:
                text = p.read_text(encoding="gb18030")
            except UnicodeDecodeError as exc:
                raise ValueError("无法识别文本编码，请另存为 UTF-8") from exc
    if not text.strip() or "\x00" in text:
        raise ValueError("没有可读文字。请先识别扫描件，或粘贴文书正文。")
    if len(text) > MAX_TEXT:
        raise ValueError("文字超过 30 万字，请按文书分开上传")
    return text.strip()
