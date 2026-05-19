from __future__ import annotations

from datetime import timedelta
from decimal import Decimal
from difflib import SequenceMatcher

from .models import CardTransaction, MatchResult, MatchStatus, ReceiptExtraction


class CardMatcher:
    def __init__(self, *, amount_tolerance: Decimal = Decimal("100"), hours_window: int = 72) -> None:
        self.amount_tolerance = amount_tolerance
        self.window = timedelta(hours=hours_window)

    def match(self, receipt: ReceiptExtraction, ledger: list[CardTransaction]) -> MatchResult:
        if receipt.confidence < 0.55:
            return MatchResult(MatchStatus.LOW_CONFIDENCE, 0.0, None, "Receipt OCR confidence is too low")
        if receipt.payment_method == "cash":
            return MatchResult(MatchStatus.CASH_PAYMENT, 0.0, None, "Cash receipts are not auto-submitted as card expense")

        best: tuple[float, CardTransaction, str] | None = None
        for transaction in ledger:
            score, reason = self._score(receipt, transaction)
            if best is None or score > best[0]:
                best = (score, transaction, reason)

        if best is None:
            return MatchResult(MatchStatus.NO_MATCH, 0.0, None, "No card transactions were returned by neon-ess")

        score, transaction, reason = best
        if score < 0.72:
            return MatchResult(MatchStatus.NO_MATCH, score, transaction, reason)
        return MatchResult(MatchStatus.MATCHED, score, transaction, reason)

    def _score(self, receipt: ReceiptExtraction, transaction: CardTransaction) -> tuple[float, str]:
        score = 0.0
        reasons: list[str] = []

        amount_delta = abs(receipt.amount - transaction.amount)
        if amount_delta <= self.amount_tolerance:
            score += 0.38
            reasons.append("amount")
        elif amount_delta <= Decimal("1000"):
            score += 0.18
            reasons.append("near_amount")

        time_delta = abs(receipt.purchased_at - transaction.purchased_at)
        if time_delta <= self.window:
            score += 0.22
            reasons.append("time")

        if receipt.card_last4 and receipt.card_last4 == transaction.card_last4:
            score += 0.22
            reasons.append("card_last4")

        merchant_score = SequenceMatcher(
            None,
            _normalize(receipt.merchant),
            _normalize(transaction.merchant),
        ).ratio()
        if merchant_score >= 0.70:
            score += 0.18
            reasons.append("merchant")
        elif merchant_score >= 0.45:
            score += 0.08
            reasons.append("near_merchant")

        if receipt.approval_no and receipt.approval_no == transaction.approval_no:
            score = max(score, 0.96)
            reasons.append("approval_no")

        return min(score, 1.0), ",".join(reasons) or "weak_match"


def _normalize(value: str) -> str:
    return "".join(ch.lower() for ch in value if ch.isalnum())
