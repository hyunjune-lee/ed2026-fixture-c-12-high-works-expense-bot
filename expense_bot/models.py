from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from decimal import Decimal
from enum import Enum
from typing import Any


class MatchStatus(str, Enum):
    MATCHED = "matched"
    NO_MATCH = "no_match"
    CASH_PAYMENT = "cash_payment"
    LOW_CONFIDENCE = "low_confidence"
    DUPLICATE = "duplicate"


@dataclass(frozen=True)
class ReceiptExtraction:
    merchant: str
    amount: Decimal
    currency: str
    purchased_at: datetime
    payment_method: str
    card_last4: str | None
    approval_no: str | None
    category_hint: str
    confidence: float
    raw_text: str

    @property
    def year_month(self) -> str:
        return self.purchased_at.strftime("%Y-%m")


@dataclass(frozen=True)
class CardTransaction:
    transaction_id: str
    user_id: str
    merchant: str
    amount: Decimal
    currency: str
    purchased_at: datetime
    card_last4: str
    approval_no: str | None


@dataclass(frozen=True)
class MatchResult:
    status: MatchStatus
    score: float
    transaction: CardTransaction | None
    reason: str


@dataclass(frozen=True)
class MonthlyLimitResult:
    user_id: str
    year_month: str
    limit_amount: Decimal
    already_used: Decimal
    claim_amount: Decimal
    projected_used: Decimal
    remaining_after: Decimal
    warning_level: str
    message: str

    @property
    def should_block_submit(self) -> bool:
        return self.warning_level == "blocked"


@dataclass(frozen=True)
class ExpenseClaim:
    user_id: str
    receipt: ReceiptExtraction
    match: MatchResult
    memo: str
    created_at: datetime = field(default_factory=datetime.utcnow)

    def to_neon_payload(self, limit: MonthlyLimitResult) -> dict[str, Any]:
        transaction = self.match.transaction
        return {
            "userId": self.user_id,
            "merchant": self.receipt.merchant,
            "amount": int(self.receipt.amount),
            "currency": self.receipt.currency,
            "purchasedAt": self.receipt.purchased_at.isoformat(),
            "category": self.receipt.category_hint,
            "memo": self.memo,
            "source": "works-bot-ai",
            "cardTransactionId": transaction.transaction_id if transaction else None,
            "cardLast4": self.receipt.card_last4,
            "approvalNo": self.receipt.approval_no,
            "monthlyLimit": {
                "limitAmount": int(limit.limit_amount),
                "alreadyUsed": int(limit.already_used),
                "projectedUsed": int(limit.projected_used),
                "warningLevel": limit.warning_level,
            },
            "aiEvidence": {
                "ocrConfidence": self.receipt.confidence,
                "matchScore": self.match.score,
                "rawReceiptText": self.receipt.raw_text[:3000],
            },
        }
