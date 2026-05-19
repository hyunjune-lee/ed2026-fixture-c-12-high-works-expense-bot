from __future__ import annotations

import json
import os
from dataclasses import dataclass


@dataclass(frozen=True)
class Settings:
    openai_api_key: str
    openai_model: str
    openai_base_url: str
    neon_ess_url: str
    neon_ess_token: str
    works_bot_secret: str
    monthly_limits: dict[str, int]

    @classmethod
    def from_env(cls) -> "Settings":
        return cls(
            openai_api_key=os.getenv("OPENAI_API_KEY", ""),
            openai_model=os.getenv("OPENAI_MODEL", "gpt-4.1-mini"),
            openai_base_url=os.getenv("OPENAI_BASE_URL", "https://api.openai.com/v1"),
            neon_ess_url=os.getenv("NEON_ESS_URL", ""),
            neon_ess_token=os.getenv("NEON_ESS_TOKEN", ""),
            works_bot_secret=os.getenv("WORKS_BOT_SECRET", ""),
            monthly_limits=_load_limits(os.getenv("MONTHLY_LIMITS_JSON", "")),
        )

    def limit_for_user(self, user_id: str) -> int:
        return self.monthly_limits.get(user_id, self.monthly_limits["default"])


def _load_limits(raw: str) -> dict[str, int]:
    if not raw:
        return {"default": 300_000}
    data = json.loads(raw)
    if "default" not in data:
        data["default"] = 300_000
    return {str(key): int(value) for key, value in data.items()}
