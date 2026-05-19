from __future__ import annotations

import base64
import json
from datetime import datetime
from decimal import Decimal
from pathlib import Path

from .llm import LLMClient
from .models import ReceiptExtraction


PROMPT_PATH = Path(__file__).resolve().parents[1] / "prompts" / "receipt_ocr.md"


class ReceiptOcrService:
    def __init__(self, llm: LLMClient) -> None:
        self.llm = llm
        self.system_prompt = PROMPT_PATH.read_text(encoding="utf-8")

    async def extract(
        self,
        *,
        image_bytes: bytes,
        image_mime_type: str,
        user_locale: str = "ko-KR",
    ) -> ReceiptExtraction:
        image_base64 = base64.b64encode(image_bytes).decode("ascii")
        schema_request = {
            "task": "extract_expense_receipt",
            "locale": user_locale,
            "required_fields": [
                "merchant",
                "amount",
                "currency",
                "purchased_at",
                "payment_method",
                "card_last4",
                "approval_no",
                "category_hint",
                "confidence",
                "raw_text",
            ],
            "edge_case_policy": {
                "blurred": "return confidence below 0.55 and explain in raw_text",
                "cash_payment": "payment_method must be cash",
                "missing_card": "card_last4 may be null, do not fabricate",
            },
        }
        data = await self.llm.complete_json(
            self.system_prompt,
            json.dumps(schema_request, ensure_ascii=False),
            image_base64=image_base64,
            image_mime_type=image_mime_type,
        )
        return ReceiptExtraction(
            merchant=str(data.get("merchant") or "").strip(),
            amount=Decimal(str(data["amount"])),
            currency=str(data.get("currency") or "KRW"),
            purchased_at=_parse_datetime(str(data["purchased_at"])),
            payment_method=str(data.get("payment_method") or "unknown").lower(),
            card_last4=_clean_last4(data.get("card_last4")),
            approval_no=_clean_optional(data.get("approval_no")),
            category_hint=str(data.get("category_hint") or "general"),
            confidence=float(data.get("confidence") or 0),
            raw_text=str(data.get("raw_text") or ""),
        )


def _parse_datetime(raw: str) -> datetime:
    normalized = raw.replace("Z", "+00:00")
    return datetime.fromisoformat(normalized)


def _clean_last4(value: object) -> str | None:
    if value is None:
        return None
    digits = "".join(ch for ch in str(value) if ch.isdigit())
    return digits[-4:] if len(digits) >= 4 else None


def _clean_optional(value: object) -> str | None:
    if value is None:
        return None
    text = str(value).strip()
    return text or None
