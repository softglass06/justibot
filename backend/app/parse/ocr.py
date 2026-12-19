"""OCR 接口（扫描件 / 图片）。

可插拔：本地 PaddleOCR 或云 OCR（百度/腾讯）。当前为占位，
接入后实现 image_to_text 即可，其余管道无需改动。
"""
from __future__ import annotations

from abc import ABC, abstractmethod


class OCREngine(ABC):
    @abstractmethod
    def image_to_text(self, path: str) -> str:
        ...


class NullOCR(OCREngine):
    """默认占位：返回空串，扫描件暂时跳过（后续接 PaddleOCR）。"""

    def image_to_text(self, path: str) -> str:
        return ""


_default_engine = NullOCR()


def get_ocr_engine() -> OCREngine:
    return _default_engine
