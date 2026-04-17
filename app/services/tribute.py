from __future__ import annotations

import hashlib
import hmac
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any


class TributeSignatureError(Exception):
    pass


def verify_signature(raw_body: bytes, header_value: str | None, secret: str) -> None:
    if not secret:
        raise TributeSignatureError("webhook secret is not configured")
    if not header_value:
        raise TributeSignatureError("missing signature header")
    expected = hmac.new(secret.encode("utf-8"), raw_body, hashlib.sha256).hexdigest()
    provided = header_value.strip().lower()
    if provided.startswith("sha256="):
        provided = provided[len("sha256=") :]
    if not hmac.compare_digest(expected, provided):
        raise TributeSignatureError("signature mismatch")


@dataclass(slots=True)
class TributeDonation:
    payment_id: str
    amount: float
    currency: str
    tg_user_id: int | None
    username: str | None
    display_name: str | None
    message: str | None
    created_at: datetime


def _as_float(value: Any) -> float:
    if value is None:
        return 0.0
    if isinstance(value, (int, float)):
        return float(value)
    return float(str(value).replace(" ", "").replace(",", "."))


def _parse_ts(value: Any) -> datetime:
    if not value:
        return datetime.now(timezone.utc)
    if isinstance(value, (int, float)):
        return datetime.fromtimestamp(float(value), tz=timezone.utc)
    try:
        return datetime.fromisoformat(str(value).replace("Z", "+00:00"))
    except ValueError:
        return datetime.now(timezone.utc)


def parse_payload(payload: dict[str, Any]) -> TributeDonation:
    """Normalise a Tribute webhook payload into a TributeDonation.

    Tribute's real payloads vary by product (one-off, subscription, etc.); we
    accept both the flat shape and a `{event, data: {...}}` envelope.
    """

    data = payload.get("data") if isinstance(payload.get("data"), dict) else payload
    payment_id = str(
        data.get("payment_id")
        or data.get("id")
        or data.get("order_id")
        or data.get("transaction_id")
        or ""
    )
    if not payment_id:
        raise ValueError("payload has no payment/order/transaction id")

    amount = _as_float(data.get("amount") or data.get("sum") or data.get("value"))
    currency = str(data.get("currency") or data.get("currency_code") or "RUB").upper()

    user = data.get("user") if isinstance(data.get("user"), dict) else {}
    tg_user_id_raw = (
        data.get("tg_user_id")
        or data.get("telegram_user_id")
        or user.get("telegram_id")
        or user.get("id")
    )
    tg_user_id = int(tg_user_id_raw) if tg_user_id_raw not in (None, "") else None
    username = data.get("username") or user.get("username")
    display_name = (
        data.get("name")
        or user.get("name")
        or user.get("first_name")
        or user.get("display_name")
    )
    message = data.get("message") or data.get("comment")
    created_at = _parse_ts(data.get("created_at") or data.get("timestamp") or data.get("paid_at"))

    return TributeDonation(
        payment_id=payment_id,
        amount=amount,
        currency=currency,
        tg_user_id=tg_user_id,
        username=(username or None),
        display_name=(display_name or None),
        message=(message or None),
        created_at=created_at,
    )
