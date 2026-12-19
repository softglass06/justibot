"""全局配置。用环境变量覆盖，默认即可离线跑通规则路径。"""
from __future__ import annotations

import os
from dataclasses import dataclass, field


@dataclass
class Settings:
    app_name: str = "案案通 JustiBot"
    demo_only: bool = field(default_factory=lambda: os.getenv("JUSTIBOT_DEMO_ONLY") == "1")

    # 数据目录（默认 backend/data）
    data_dir: str = field(
        default_factory=lambda: os.environ.get(
            "JUSTIBOT_DATA",
            os.path.join(os.path.dirname(__file__), "..", "..", "data"),
        )
    )

    # LLM 模式：rules（纯规则，离线）/ ollama（本地）/ cloud（云端）/ hybrid（混合）
    llm_mode: str = "rules"
    ollama_base_url: str = "http://127.0.0.1:11434"
    ollama_model: str = "qwen2.5:7b"
    cloud_base_url: str = "https://api.deepseek.com/v1"
    cloud_model: str = "deepseek-chat"
    cloud_api_key: str = field(
        default_factory=lambda: os.environ.get("JUSTIBOT_LLM_API_KEY", "")
    )

    # 期限提醒分级（天）
    warn_days: int = 7
    urgent_days: int = 3

    @property
    def db_path(self) -> str:
        return os.path.join(self.data_dir, "justibot.db")


settings = Settings()
