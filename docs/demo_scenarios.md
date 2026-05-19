# Demo Scenarios

## Happy path

Receipt image: coffee meeting, corporate card ending 4421, amount 18000 KRW.
Expected: LLM extracts the receipt, card transaction score is above 0.72,
monthly limit is evaluated, and neon-ess draft is created.

## Warning path

Existing monthly spend is 250000 KRW against a 300000 KRW limit. A 20000 KRW
claim is submitted and the bot includes a 90 percent warning in the dynamic
reply.

## Blocked path

Existing monthly spend is 290000 KRW against a 300000 KRW limit. A 20000 KRW
claim is not submitted. The bot explains the over-limit amount.

## Evidence path

Blurred image, cash receipt, duplicate approval number, and unmatched card
transactions each stop before neon-ess submission.
