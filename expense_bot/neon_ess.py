from __future__ import annotations

from datetime import datetime
from decimal import Decimal
from typing import Any

import httpx

from .models import CardTransaction, ExpenseClaim, MonthlyLimitResult


class NeonEssError(RuntimeError):
    pass


class NeonEssClient:
    def __init__(self, *, base_url: str, token: str) -> None:
        self.base_url = base_url.rstrip("/")
        self.token = token

    async def fetch_card_transactions(
        self,
        *,
        user_id: str,
        year_month: str,
    ) -> list[CardTransaction]:
        data = await self._request_json(
            "GET",
            f"/v1/users/{user_id}/corporate-card-transactions",
            params={"yearMonth": year_month},
        )
        return [_transaction_from_api(item, user_id=user_id) for item in data.get("items", [])]

    async def monthly_used_amount(self, *, user_id: str, year_month: str) -> Decimal:
        data = await self._request_json(
            "GET",
            f"/v1/users/{user_id}/expenses/monthly-summary",
            params={"yearMonth": year_month},
        )
        return Decimal(str(data.get("approvedAndDraftAmount", 0)))

    async def find_duplicate_approval(self, *, user_id: str, approval_no: str | None) -> bool:
        if not approval_no:
            return False
        data = await self._request_json(
            "GET",
            f"/v1/users/{user_id}/expenses",
            params={"approvalNo": approval_no, "source": "works-bot-ai"},
        )
        return bool(data.get("items"))

    async def submit_expense_draft(
        self,
        *,
        claim: ExpenseClaim,
        limit: MonthlyLimitResult,
    ) -> dict[str, Any]:
        payload = claim.to_neon_payload(limit)
        return await self._request_json("POST", "/v1/expenses/drafts", json=payload)

    async def _request_json(self, method: str, path: str, **kwargs: Any) -> dict[str, Any]:
        if not self.base_url:
            raise NeonEssError("NEON_ESS_URL is required for real neon-ess integration")
        headers = {"Authorization": f"Bearer {self.token}", "Content-Type": "application/json"}
        async with httpx.AsyncClient(timeout=10) as client:
            response = await client.request(method, f"{self.base_url}{path}", headers=headers, **kwargs)
        if response.status_code >= 400:
            raise NeonEssError(f"neon-ess {method} {path} failed: {response.status_code} {response.text[:300]}")
        return response.json()


def _transaction_from_api(item: dict[str, Any], *, user_id: str) -> CardTransaction:
    return CardTransaction(
        transaction_id=str(item["id"]),
        user_id=user_id,
        merchant=str(item["merchantName"]),
        amount=Decimal(str(item["amount"])),
        currency=str(item.get("currency", "KRW")),
        purchased_at=datetime.fromisoformat(str(item["purchasedAt"]).replace("Z", "+00:00")),
        card_last4=str(item["cardLast4"])[-4:],
        approval_no=str(item["approvalNo"]) if item.get("approvalNo") else None,
    )
