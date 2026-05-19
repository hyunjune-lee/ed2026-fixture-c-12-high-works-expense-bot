# Expense Autopilot Skill

Use this skill to adapt the WORKS receipt-to-neon-ess flow for another team.

## Inputs

- WORKS bot event JSON with image attachment.
- neon-ess base URL through `NEON_ESS_URL`.
- User monthly limit map through `MONTHLY_LIMITS_JSON`.

## Workflow

1. Call the receipt OCR prompt with the uploaded receipt image.
2. Match the extracted receipt to corporate-card transactions.
3. Check monthly usage and decide warning or block status.
4. Submit a neon-ess draft through HTTP only when the evidence is strong.
5. Generate the WORKS reply from the final state, not from hardcoded branches.

## Pair Prompt Notes

Finance requested duplicate approval-number checks and a hard stop for over-limit
claims. Backend requested environment-driven neon-ess endpoints so the same bot
can run against dev and staging.
