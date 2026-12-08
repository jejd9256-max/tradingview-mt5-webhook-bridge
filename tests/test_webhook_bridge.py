"""Unit tests for ExecSys TradingView-to-MT5 Webhook Bridge."""

from __future__ import annotations

import hashlib
import hmac
import json
import tempfile
import unittest
from pathlib import Path

from fastapi.testclient import TestClient

from app.main import create_app


class _FakeTelegram:
    enabled = True

    def __init__(self) -> None:
        self.sent: list[dict] = []

    async def send_signal(self, signal: dict) -> bool:
        self.sent.append(signal)
        return True


class WebhookBridgeTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmpdir = tempfile.TemporaryDirectory()
        self.base = Path(self.tmpdir.name)
        self.secret = "test_execsys_secret_42"
        self.fake_tg = _FakeTelegram()
        self.app = create_app(
            secret=self.secret,
            db_path=self.base / "signals.db",
            mt5_queue_dir=self.base / "mt5_queue",
            telegram_dispatcher=self.fake_tg,  # type: ignore[arg-type]
        )
        self.client = TestClient(self.app)

    def tearDown(self) -> None:
        self.tmpdir.cleanup()

    def test_rejects_unauthorized_secret(self) -> None:
        resp = self.client.post(
            "/webhook/tradingview",
            json={"secret": "wrong", "symbol": "EURUSD", "action": "buy", "price": 1.085},
        )
        self.assertEqual(resp.status_code, 401)

    def test_accepts_payload_secret_and_dispatches(self) -> None:
        resp = self.client.post(
            "/webhook/tradingview",
            json={
                "secret": self.secret,
                "symbol": "XAUUSD",
                "action": "buy",
                "price": 2650.5,
                "timeframe": "H1",
                "sl": 2635.0,
                "tp": 2690.0,
                "volume": 0.25,
            },
        )
        self.assertEqual(resp.status_code, 200)
        data = resp.json()
        self.assertTrue(data["telegram_sent"])
        queued_files = list((self.base / "mt5_queue").glob("signal_*.json"))
        self.assertEqual(len(queued_files), 1)
        self.assertEqual(len(self.fake_tg.sent), 1)

        recent = self.client.get("/signals").json()
        self.assertEqual(recent["count"], 1)
        self.assertEqual(recent["items"][0]["symbol"], "XAUUSD")

    def test_accepts_hmac_signature_header_without_body_secret(self) -> None:
        payload = json.dumps({"symbol": "BTCUSD", "action": "sell", "price": 98500.0}).encode("utf-8")
        sig = hmac.new(self.secret.encode("utf-8"), payload, hashlib.sha256).hexdigest()
        resp = self.client.post(
            "/webhook/tradingview",
            content=payload,
            headers={"Content-Type": "application/json", "X-Webhook-Signature": f"sha256={sig}"},
        )
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.json()["status"], "mt5_queued+telegram_sent")


if __name__ == "__main__":
    unittest.main()
