from __future__ import annotations

import json
import re
from typing import Any

import httpx


class LLMError(RuntimeError):
    pass


class LLMClient:
    def __init__(self, api_key: str, model: str, base_url: str) -> None:
        self.api_key = api_key
        self.model = model
        self.base_url = base_url.rstrip("/")

    async def complete_json(
        self,
        system_prompt: str,
        user_payload: str,
        *,
        image_base64: str | None = None,
        image_mime_type: str = "image/jpeg",
    ) -> dict[str, Any]:
        content: list[dict[str, Any]] = [{"type": "text", "text": user_payload}]
        if image_base64:
            content.append(
                {
                    "type": "image_url",
                    "image_url": {
                        "url": f"data:{image_mime_type};base64,{image_base64}",
                    },
                }
            )

        response = await self._post_chat(
            [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": content},
            ],
            response_format={"type": "json_object"},
        )
        text = response["choices"][0]["message"]["content"]
        return _parse_json_object(text)

    async def complete_text(self, system_prompt: str, user_payload: str) -> str:
        response = await self._post_chat(
            [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_payload},
            ]
        )
        return str(response["choices"][0]["message"]["content"]).strip()

    async def _post_chat(
        self,
        messages: list[dict[str, Any]],
        *,
        response_format: dict[str, str] | None = None,
    ) -> dict[str, Any]:
        if not self.api_key:
            raise LLMError("OPENAI_API_KEY is required for AI receipt processing")

        payload: dict[str, Any] = {
            "model": self.model,
            "messages": messages,
            "temperature": 0.2,
        }
        if response_format:
            payload["response_format"] = response_format

        async with httpx.AsyncClient(timeout=30) as client:
            result = await client.post(
                f"{self.base_url}/chat/completions",
                headers={"Authorization": f"Bearer {self.api_key}"},
                json=payload,
            )
        if result.status_code >= 400:
            raise LLMError(f"LLM request failed: {result.status_code} {result.text[:300]}")
        return result.json()


def _parse_json_object(text: str) -> dict[str, Any]:
    stripped = text.strip()
    if stripped.startswith("```"):
        match = re.search(r"```(?:json)?\s*(.*?)```", stripped, flags=re.DOTALL)
        if match:
            stripped = match.group(1).strip()
    data = json.loads(stripped)
    if not isinstance(data, dict):
        raise LLMError("LLM did not return a JSON object")
    return data
