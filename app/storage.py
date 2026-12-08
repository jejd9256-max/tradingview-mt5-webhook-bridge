"""SQLite audit log for verified TradingView webhook signals."""

from __future__ import annotations

import json
import sqlite3
from contextlib import closing
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


class SignalAuditStore:
    """Persists every received and dispatched webhook event."""

    def __init__(self, db_path: str | Path = "signals.db") -> None:
        self.db_path = str(db_path)
        self._init_schema()

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.db_path, check_same_thread=False)
        conn.row_factory = sqlite3.Row
        return conn

    def _init_schema(self) -> None:
        with closing(self._connect()) as conn, conn:
            conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS signals (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    symbol TEXT NOT NULL,
                    action TEXT NOT NULL,
                    price REAL,
                    timeframe TEXT,
                    volume REAL,
                    payload_json TEXT NOT NULL,
                    dispatch_status TEXT NOT NULL,
                    created_at TEXT NOT NULL
                );
                CREATE INDEX IF NOT EXISTS idx_signals_created ON signals (id DESC);
                """
            )

    def record_signal(
        self,
        symbol: str,
        action: str,
        price: float | None,
        timeframe: str,
        volume: float,
        payload: dict[str, Any],
        dispatch_status: str,
    ) -> int:
        ts = datetime.now(timezone.utc).isoformat()
        with closing(self._connect()) as conn, conn:
            cur = conn.execute(
                """
                INSERT INTO signals (symbol, action, price, timeframe, volume, payload_json, dispatch_status, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    symbol,
                    action,
                    price,
                    timeframe,
                    volume,
                    json.dumps(payload, ensure_ascii=False),
                    dispatch_status,
                    ts,
                ),
            )
            return int(cur.lastrowid)

    def list_recent(self, limit: int = 50) -> list[dict[str, Any]]:
        with closing(self._connect()) as conn, conn:
            rows = conn.execute(
                "SELECT id, symbol, action, price, timeframe, volume, dispatch_status, created_at FROM signals ORDER BY id DESC LIMIT ?",
                (max(1, min(limit, 500)),),
            ).fetchall()
        return [dict(r) for r in rows]
