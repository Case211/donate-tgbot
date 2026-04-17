from __future__ import annotations

import hashlib
import hmac
import json

import pytest

from app.services.tribute import (
    TributeSignatureError,
    parse_payload,
    verify_signature,
)


def _sign(body: bytes, secret: str) -> str:
    return hmac.new(secret.encode(), body, hashlib.sha256).hexdigest()


def test_verify_signature_accepts_valid() -> None:
    body = b'{"a":1}'
    secret = "shh"
    verify_signature(body, _sign(body, secret), secret)


def test_verify_signature_accepts_sha256_prefix() -> None:
    body = b'{"x":"y"}'
    secret = "shh"
    verify_signature(body, f"sha256={_sign(body, secret)}", secret)


def test_verify_signature_rejects_bad() -> None:
    with pytest.raises(TributeSignatureError):
        verify_signature(b"{}", "deadbeef", "shh")


def test_verify_signature_requires_secret() -> None:
    with pytest.raises(TributeSignatureError):
        verify_signature(b"{}", "aa", "")


def test_parse_payload_flat() -> None:
    raw = {
        "payment_id": "pmt_1",
        "amount": "5000.00",
        "currency": "RUB",
        "tg_user_id": 42,
        "username": "avoqz",
        "message": "держись",
        "created_at": "2026-04-17T10:00:00Z",
    }
    parsed = parse_payload(raw)
    assert parsed.payment_id == "pmt_1"
    assert parsed.amount == 5000.0
    assert parsed.currency == "RUB"
    assert parsed.tg_user_id == 42
    assert parsed.username == "avoqz"


def test_parse_payload_enveloped() -> None:
    raw = {
        "event": "donation.succeeded",
        "data": {
            "order_id": "ord_9",
            "sum": 1500,
            "currency_code": "usd",
            "user": {"telegram_id": 7, "username": "x", "first_name": "X"},
        },
    }
    parsed = parse_payload(raw)
    assert parsed.payment_id == "ord_9"
    assert parsed.amount == 1500.0
    assert parsed.currency == "USD"
    assert parsed.tg_user_id == 7
    assert parsed.username == "x"


def test_parse_payload_requires_id() -> None:
    with pytest.raises(ValueError):
        parse_payload({"amount": 10, "currency": "RUB"})


def test_signed_roundtrip_roundtrips_json() -> None:
    body = json.dumps({"payment_id": "p", "amount": 10, "currency": "RUB"}).encode()
    secret = "s3cret"
    verify_signature(body, _sign(body, secret), secret)
