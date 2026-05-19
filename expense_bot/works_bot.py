from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import httpx

from .card_matcher import CardMatcher
from .config import Settings
from .limits import MonthlyLimitEngine
from .llm import LLMClient
from .models import ExpenseClaim, MatchStatus
from .neon_ess import NeonEssClient
from .receipt_ai import ReceiptOcrService


BOT_PROMPT_PATH = Path(__file__).resolve().parents[1] / "prompts" / "bot_reply.md"


@dataclass(frozen=True)
class BotReply:
    text: str
    quick_replies: list[str]
    metadata: dict[str, Any]

    def to_works_response(self) -> dict[str, Any]:
        return {
            "content": {
                "type": "text",
                "text": self.text,
            },
            "quickReply": {
                "items": [{"label": label, "type": "message", "text": label} for label in self.quick_replies[:5]],
            },
            "metadata": self.metadata,
        }


class DynamicReplyGenerator:
    def __init__(self, llm: LLMClient) -> None:
        self.llm = llm
        self.system_prompt = BOT_PROMPT_PATH.read_text(encoding="utf-8")

    async def compose(self, *, state: str, facts: dict[str, Any]) -> BotReply:
        data = await self.llm.complete_json(
            self.system_prompt,
            json.dumps({"state": state, "facts": facts}, ensure_ascii=False),
        )
        return BotReply(
            text=str(data["text"]),
            quick_replies=[str(item) for item in data.get("quick_replies", [])],
            metadata={"state": state, "llm": "dynamic"},
        )


class ExpenseBotOrchestrator:
    def __init__(
        self,
        *,
        settings: Settings,
        llm: LLMClient,
        ess: NeonEssClient,
    ) -> None:
        self.settings = settings
        self.ocr = ReceiptOcrService(llm)
        self.matcher = CardMatcher()
        self.limits = MonthlyLimitEngine()
        self.ess = ess
        self.reply = DynamicReplyGenerator(llm)

    async def handle_works_event(self, event: dict[str, Any]) -> BotReply:
        user_id = _extract_user_id(event)
        attachments = _extract_image_attachments(event)
        if not attachments:
            return await self.reply.compose(
                state="needs_receipt",
                facts={"user_id": user_id, "message": _extract_text(event)},
            )

        image = attachments[0]
        image_bytes = await _download_bytes(image["url"])
        receipt = await self.ocr.extract(
            image_bytes=image_bytes,
            image_mime_type=image.get("contentType", "image/jpeg"),
        )

        duplicate = await self.ess.find_duplicate_approval(user_id=user_id, approval_no=receipt.approval_no)
        if duplicate:
            return await self.reply.compose(
                state="duplicate",
                facts={"merchant": receipt.merchant, "approval_no": receipt.approval_no},
            )

        ledger = await self.ess.fetch_card_transactions(user_id=user_id, year_month=receipt.year_month)
        match = self.matcher.match(receipt, ledger)
        if match.status != MatchStatus.MATCHED:
            return await self.reply.compose(
                state=match.status.value,
                facts={
                    "merchant": receipt.merchant,
                    "amount": int(receipt.amount),
                    "reason": match.reason,
                    "candidate_transaction_id": match.transaction.transaction_id if match.transaction else None,
                },
            )

        already_used = await self.ess.monthly_used_amount(user_id=user_id, year_month=receipt.year_month)
        limit = self.limits.evaluate(
            user_id=user_id,
            year_month=receipt.year_month,
            limit_amount=self.settings.limit_for_user(user_id),
            already_used=already_used,
            claim_amount=receipt.amount,
        )
        claim = ExpenseClaim(
            user_id=user_id,
            receipt=receipt,
            match=match,
            memo=f"Auto drafted from WORKS receipt, match={match.reason}",
        )

        if limit.should_block_submit:
            return await self.reply.compose(
                state="limit_blocked",
                facts={"merchant": receipt.merchant, "amount": int(receipt.amount), "limit": limit.message},
            )

        draft = await self.ess.submit_expense_draft(claim=claim, limit=limit)
        return await self.reply.compose(
            state="draft_created",
            facts={
                "draft_id": draft.get("id"),
                "merchant": receipt.merchant,
                "amount": int(receipt.amount),
                "monthly_limit_message": limit.message,
                "warning_level": limit.warning_level,
                "match_score": match.score,
            },
        )


def _extract_user_id(event: dict[str, Any]) -> str:
    source = event.get("source") or {}
    return str(source.get("userId") or event.get("userId") or "unknown-user")


def _extract_text(event: dict[str, Any]) -> str:
    content = event.get("content") or {}
    return str(content.get("text") or event.get("text") or "")


def _extract_image_attachments(event: dict[str, Any]) -> list[dict[str, Any]]:
    content = event.get("content") or {}
    attachments = content.get("attachments") or event.get("attachments") or []
    return [
        item
        for item in attachments
        if str(item.get("contentType", "")).startswith("image/") and item.get("url")
    ]


async def _download_bytes(url: str) -> bytes:
    async with httpx.AsyncClient(timeout=10) as client:
        response = await client.get(url)
    response.raise_for_status()
    return response.content
