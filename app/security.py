"""Constant-time secret and HMAC-SHA256 webhook verification helpers."""

from __future__ import annotations

import hashlib
import hmac


def verify_hmac_signature(raw_body: bytes, secret: str, signature_header: str | None) -> bool:
    """Validate optional `X-Webhook-Signature` (`sha256=<hex>` or `<hex>`) using constant-time compare."""
    if not signature_header or not secret:
        return False
    provided = signature_header.strip()
    if provided.lower().startswith("sha256="):
        provided = provided.split("=", 1)[1].strip()
    expected = hmac.new(secret.encode("utf-8"), raw_body, hashlib.sha256).hexdigest()
    return hmac.compare_digest(expected.lower(), provided.lower())


def verify_payload_secret(payload_secret: str | None, expected_secret: str) -> bool:
    """Validate JSON body `secret` field in constant time."""
    if not payload_secret or not expected_secret:
        return False
    return hmac.compare_digest(payload_secret.encode("utf-8"), expected_secret.encode("utf-8"))
