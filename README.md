# ExecSys TradingView-to-MT5 Webhook Bridge (`FastAPI` + Telegram + MT5 Queue)

Lightweight, self-hosted webhook receiver that verifies incoming TradingView Pine Script alerts (secret token + optional HMAC-SHA256 signature), logs them to SQLite, sends formatted trade alerts to Telegram, and writes atomic JSON order instructions for MetaTrader 5 (MQL5) Expert Advisors.

## Features
- **Zero Monthly Fees:** Deploy on any $5/mo Linux VPS or local Windows host alongside MT5.
- **Constant-Time Auth Verification:** Validates webhook passphrase or `X-Webhook-Signature` HMAC-SHA256 before queuing.
- **Instant Telegram + MT5 Dispatch:** Sends structured alerts (`symbol`, `action`, `price`, `sl`, `tp`, `volume`) to Telegram and appends verified execution instructions for MT5 EA pickup.
- **SQLite Audit Log:** Tracks every incoming signal ID, validation outcome, and dispatch target.

## Quick Start
```bash
python -m venv .venv
source .venv/bin/activate  # Windows: .venv\Scripts\activate
pip install -r requirements.txt

export TV_WEBHOOK_SECRET="change_me_to_long_random_secret"
uvicorn app.main:app --host 0.0.0.0 --port 8080
```

## Example TradingView Alert JSON
```json
{
  "secret": "change_me_to_long_random_secret",
  "symbol": "{{ticker}}",
  "action": "{{strategy.order.action}}",
  "price": "{{close}}",
  "timeframe": "{{interval}}",
  "sl": 0,
  "tp": 0,
  "volume": 0.1
}
```

## Running Tests
```bash
python -m unittest discover -s tests -v
```

---
Built by **ExecSys** — Custom Pine Script v5 strategies, MQL5 Expert Advisors, and multi-account webhook routers on a fixed-price basis with 24–48h delivery.
