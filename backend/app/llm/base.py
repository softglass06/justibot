"""LLM 提供方统一接口（可插拔）。"""
from __future__ import annotations

from abc import ABC, abstractmethod


class LLMProvider(ABC):
    name: str = "base"

    @abstractmethod
    def complete(self, prompt: str, system: str | None = None, json_mode: bool = False) -> str:
        """返回文本；json_mode=True 时返回 JSON 字符串。"""
        ...
