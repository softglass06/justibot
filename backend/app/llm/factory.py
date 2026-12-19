"""LLM 提供方工厂。混合模式：本地做分类/抽取，云端做复杂理解/问答。"""
from __future__ import annotations

from ..core.config import settings
from .base import LLMProvider
from .ollama import OllamaProvider
from .openai_compat import OpenAICompatProvider


def get_local_provider() -> LLMProvider | None:
    if settings.llm_mode in ("ollama", "hybrid"):
        return OllamaProvider(settings.ollama_base_url, settings.ollama_model)
    return None


def get_cloud_provider() -> LLMProvider | None:
    if settings.llm_mode in ("cloud", "hybrid") and settings.cloud_api_key:
        return OpenAICompatProvider(settings.cloud_base_url, settings.cloud_model, settings.cloud_api_key)
    return None


def get_provider(kind: str = "default") -> LLMProvider | None:
    """kind: "local" | "cloud" | "default"（按 llm_mode 自动选）。"""
    if kind == "cloud":
        return get_cloud_provider()
    if kind == "local":
        return get_local_provider()
    if settings.llm_mode == "cloud":
        return get_cloud_provider()
    if settings.llm_mode in ("ollama", "hybrid"):
        return get_local_provider()
    return None
