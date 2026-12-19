"""云端 OpenAI 兼容 API 提供方（DeepSeek / Qwen / GLM / 通义 等）。"""
from __future__ import annotations

import httpx

from .base import LLMProvider


class OpenAICompatProvider(LLMProvider):
    name = "openai_compat"

    def __init__(self, base_url: str = "https://api.deepseek.com/v1",
                 model: str = "deepseek-chat", api_key: str = ""):
        self.base_url = base_url.rstrip("/")
        self.model = model
        self.api_key = api_key

    def complete(self, prompt: str, system: str | None = None, json_mode: bool = False) -> str:
        msgs: list[dict] = []
        if system:
            msgs.append({"role": "system", "content": system})
        msgs.append({"role": "user", "content": prompt})
        body: dict = {"model": self.model, "messages": msgs}
        if json_mode:
            body["response_format"] = {"type": "json_object"}
        headers = {"Authorization": f"Bearer {self.api_key}"}
        r = httpx.post(f"{self.base_url}/chat/completions", json=body, headers=headers, timeout=120)
        r.raise_for_status()
        return r.json()["choices"][0]["message"]["content"]
