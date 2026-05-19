from __future__ import annotations

from decimal import Decimal

from .models import MonthlyLimitResult


class MonthlyLimitEngine:
    def evaluate(
        self,
        *,
        user_id: str,
        year_month: str,
        limit_amount: int | Decimal,
        already_used: int | Decimal,
        claim_amount: int | Decimal,
    ) -> MonthlyLimitResult:
        limit = Decimal(str(limit_amount))
        used = Decimal(str(already_used))
        claim = Decimal(str(claim_amount))
        projected = used + claim
        remaining = limit - projected

        if projected > limit:
            level = "blocked"
            message = f"Monthly limit exceeded by {abs(remaining):,.0f} KRW."
        elif projected >= limit * Decimal("0.90"):
            level = "warning"
            message = f"Monthly expense limit is at {(projected / limit) * 100:.1f}%."
        else:
            level = "ok"
            message = f"{remaining:,.0f} KRW remains after this claim."

        return MonthlyLimitResult(
            user_id=user_id,
            year_month=year_month,
            limit_amount=limit,
            already_used=used,
            claim_amount=claim,
            projected_used=projected,
            remaining_after=remaining,
            warning_level=level,
            message=message,
        )
