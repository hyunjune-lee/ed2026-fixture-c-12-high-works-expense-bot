# Expense Autopilot for WORKS

Small hackathon repo for a WORKS bot that submits neon-ess expense drafts from
receipt photos. The root `readme.html` is the presentation deck. Source code is
under `expense_bot/`.

## Local smoke test

```bash
pip install -e .
uvicorn expense_bot.app:app --reload
curl http://127.0.0.1:8000/healthz
```

The live path requires `OPENAI_API_KEY`, `NEON_ESS_URL`, and `NEON_ESS_TOKEN`.
