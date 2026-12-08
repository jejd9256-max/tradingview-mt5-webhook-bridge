"""FastAPI server receiving TradingView alerts and routing to MT5 & Telegram."""

from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any, Literal

from fastapi import FastAPI, Header, HTTPException, Query, Request
from pydantic import BaseModel, Field

from app.dispatchers import Mt5QueueDispatcher, TelegramDispatcher
from app.security import verify_hmac_signature, verify_payload_secret
from app.storage import SignalAuditStore


class TradingViewAlert(BaseModel):
    secret: str | None = Field(default=None)
    symbol: str = Field(..., min_length=1, max_length=32)
    action: Literal["buy", "sell", "close", "close_long", "close_short"]
    price: float | None = Field(default=None, ge=0)
    timeframe: str = Field(default="M15", max_length=16)
    sl: float = Field(default=0.0, ge=0)
    tp: float = Field(default=0.0, ge=0)
    volume: float = Field(default=0.1, gt=0, le=100.0)


def create_app(
    secret: str | None = None,
    db_path: str | Path | None = None,
    mt5_queue_dir: str | Path | None = None,
    telegram_dispatcher: TelegramDispatcher | None = None,
) -> FastAPI:
    expected_secret = secret if secret is not None else os.getenv("TV_WEBHOOK_SECRET", "execsys_dev_secret")
    store = SignalAuditStore(db_path or os.getenv("SIGNALS_DB_PATH", "signals.db"))
    mt5 = Mt5QueueDispatcher(mt5_queue_dir or os.getenv("MT5_QUEUE_DIR", "mt5_queue"))
    tg = telegram_dispatcher or TelegramDispatcher(
        bot_token=os.getenv("TELEGRAM_BOT_TOKEN", ""),
        chat_id=os.getenv("TELEGRAM_CHAT_ID", ""),
    )

    application = FastAPI(title="ExecSys TradingView-MT5 Webhook Bridge", version="1.0.0")
    application.state.store = store
    application.state.mt5 = mt5

    @application.get("/health")
    def health() -> dict[str, Any]:
        return {"status": "ok", "telegram_enabled": tg.enabled, "mt5_queue": str(mt5.queue_dir)}

    @application.post("/webhook/tradingview")
    async def receive_webhook(
        request: Request,
        x_webhook_signature: str | None = Header(default=None),
    ) -> dict[str, Any]:
        raw_body = await request.body()
        try:
            raw_json = json.loads(raw_body.decode("utf-8"))
        except Exception as exc:
            raise HTTPException(status_code=400, detail="Invalid JSON payload") from exc

        sig_ok = verify_hmac_signature(raw_body, expected_secret, x_webhook_signature)
        sec_ok = verify_payload_secret(raw_json.get("secret") if isinstance(raw_json, dict) else None, expected_secret)
        if not (sig_ok or sec_ok):
            raise HTTPException(status_code=401, detail="Invalid webhook signature or secret")

        alert = TradingViewAlert.model_validate(raw_json)
        clean_signal = alert.model_dump(exclude={"secret"})
        mt5_file = mt5.enqueue(clean_signal)

        tg_sent = False
        status = "mt5_queued"
        if tg.enabled:
            try:
                tg_sent = await tg.send_signal(clean_signal)
                if tg_sent:
                    status = "mt5_queued+telegram_sent"
            except Exception as exc:
                status = f"mt5_queued+telegram_err:{exc}"

        signal_id = store.record_signal(
            symbol=alert.symbol,
            action=alert.action,
            price=alert.price,
            timeframe=alert.timeframe,
            volume=alert.volume,
            payload=clean_signal,
            dispatch_status=status,
        )
        return {
            "id": signal_id,
            "status": status,
            "mt5_file": mt5_file.name,
            "telegram_sent": tg_sent,
        }

    @application.get("/signals")
    def list_signals(limit: int = Query(default=50, ge=1, le=500)) -> dict[str, Any]:
        items = store.list_recent(limit=limit)
        return {"count": len(items), "items": items}

    return application


app = create_app()
