from __future__ import annotations

import hashlib
import hmac

from fastapi import FastAPI, Header, HTTPException, Request

from .config import Settings
from .llm import LLMClient
from .neon_ess import NeonEssClient
from .works_bot import ExpenseBotOrchestrator


settings = Settings.from_env()
llm = LLMClient(
    api_key=settings.openai_api_key,
    model=settings.openai_model,
    base_url=settings.openai_base_url,
)
ess = NeonEssClient(base_url=settings.neon_ess_url, token=settings.neon_ess_token)
orchestrator = ExpenseBotOrchestrator(settings=settings, llm=llm, ess=ess)

app = FastAPI(title="WORKS Expense Autopilot")


@app.get("/healthz")
async def healthz() -> dict[str, str]:
    return {"status": "ok"}


@app.post("/works/webhook")
async def works_webhook(
    request: Request,
    x_works_signature: str | None = Header(default=None),
) -> dict[str, object]:
    body = await request.body()
    _verify_works_signature(body, x_works_signature)
    event = await request.json()
    reply = await orchestrator.handle_works_event(event)
    return reply.to_works_response()


def _verify_works_signature(body: bytes, signature: str | None) -> None:
    if not settings.works_bot_secret:
        return
    expected = hmac.new(
        settings.works_bot_secret.encode("utf-8"),
        body,
        hashlib.sha256,
    ).hexdigest()
    if not signature or not hmac.compare_digest(expected, signature):
        raise HTTPException(status_code=401, detail="Invalid WORKS signature")
