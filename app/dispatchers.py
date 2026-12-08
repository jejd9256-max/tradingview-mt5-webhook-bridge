"""Signal dispatchers for Telegram Bot API and MetaTrader 5 EA file queue."""

from __future__ import annotations

import json
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import httpx


class Mt5QueueDispatcher:
    """Writes atomic JSON order files polled by an MQL5 Expert Advisor in Common\\Files."""

    def __init__(self, queue_dir: str | Path = "mt5_queue") -> None:
        self.queue_dir = Path(queue_dir)
        self.queue_dir.mkdir(parents=True, exist_ok=True)

    def enqueue(self, signal: dict[str, Any]) -> Path:
        file_id = f"{int(datetime.now(timezone.utc).timestamp() * 1000)}_{uuid.uuid4().hex[:8]}"
        tmp = self.queue_dir / f".tmp_{file_id}.json"
        final = self.queue_dir / f"signal_{file_id}.json"
        tmp.write_text(json.dumps(signal, indent=2, ensure_ascii=False), encoding="utf-8")
        tmp.replace(final)
        return final


class TelegramDispatcher:
    """Asynchronously forwards verified TradingView alerts to a Telegram chat."""

    def __init__(self, bot_token: str = "", chat_id: str = "") -> None:
        self.bot_token = bot_token.strip()
        self.chat_id = chat_id.strip()

    @property
    def enabled(self) -> bool:
        return bool(self.bot_token and self.chat_id)

    async def send_signal(self, signal: dict[str, Any]) -> bool:
        if not self.enabled:
            return False
        text = (
            f"[ExecSys Signal] {signal['action'].upper()} {signal['symbol']}\n"
            f"Price: {signal.get('price')} | TF: {signal.get('timeframe', '-')}\n"
            f"SL: {signal.get('sl', 0)} | TP: {signal.get('tp', 0)} | Lots: {signal.get('volume', 0.1)}"
        )
        url = f"https://api.telegram.org/bot{self.bot_token}/sendMessage"
        async with httpx.AsyncClient(timeout=8.0) as client:
            resp = await client.post(url, json={"chat_id": self.chat_id, "text": text})
            resp.raise_for_status()
        return True
