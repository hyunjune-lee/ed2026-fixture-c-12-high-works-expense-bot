from expense_bot.limits import MonthlyLimitEngine


def test_warning_when_projected_usage_reaches_ninety_percent() -> None:
    result = MonthlyLimitEngine().evaluate(
        user_id="u-100",
        year_month="2026-05",
        limit_amount=300_000,
        already_used=250_000,
        claim_amount=20_000,
    )

    assert result.warning_level == "warning"
    assert result.remaining_after == 30_000


def test_blocks_when_claim_exceeds_monthly_limit() -> None:
    result = MonthlyLimitEngine().evaluate(
        user_id="u-100",
        year_month="2026-05",
        limit_amount=300_000,
        already_used=290_000,
        claim_amount=20_000,
    )

    assert result.warning_level == "blocked"
    assert result.should_block_submit
