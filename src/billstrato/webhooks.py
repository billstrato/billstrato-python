"""Webhook signatures and events.

>>> event = billstrato.webhooks.construct_event(request.body, request.headers["Billstrato-Signature"], secret)
>>> if event.type == "customer.entitlements_changed":
...     grant(event.data.customer.app_user_id, event.data.active)

Use the raw body, before any JSON parser touches it.
"""

from __future__ import annotations

import hashlib
import hmac
import json
import time
from typing import Iterable, List, Optional, Sequence, Union

from ._models import Event, from_dict

SIGNATURE_HEADER = "Billstrato-Signature"
EVENT_ID_HEADER = "Billstrato-Event-Id"
DEFAULT_TOLERANCE = 300  # seconds


class SignatureVerificationError(ValueError):
    """The signature is missing, too old, or does not match the endpoint secret."""


def _secrets(secret: Union[str, Sequence[str]]) -> List[str]:
    return [secret] if isinstance(secret, str) else [s for s in secret if s]


def _bytes(payload: Union[bytes, bytearray, str]) -> bytes:
    return payload.encode() if isinstance(payload, str) else bytes(payload)


def verify_signature(
    payload: Union[bytes, bytearray, str],
    header: Optional[str],
    secret: Union[str, Sequence[str]],
    *,
    tolerance: int = DEFAULT_TOLERANCE,
    now: Optional[float] = None,
) -> None:
    """Raises SignatureVerificationError unless ``header`` signs ``payload``.

    Pass a list of secrets while you rotate: the server signs with both for 24 hours.
    """
    ts: Optional[int] = None
    sigs: List[bytes] = []
    for part in (header or "").split(","):
        k, _, v = part.strip().partition("=")
        if k == "t":
            try:
                ts = int(v)
            except ValueError:
                raise SignatureVerificationError("the signature timestamp is malformed") from None
        elif k == "v1":
            try:
                sigs.append(bytes.fromhex(v))
            except ValueError:
                continue
    if ts is None or not sigs:
        raise SignatureVerificationError("the Billstrato-Signature header is missing or malformed")
    current = time.time() if now is None else now
    if abs(current - ts) > tolerance:
        raise SignatureVerificationError("the signature timestamp is outside the tolerance")
    body = _bytes(payload)
    for s in _secrets(secret):
        want = hmac.new(s.encode(), f"{ts}.".encode() + body, hashlib.sha256).digest()
        if any(hmac.compare_digest(want, got) for got in sigs):
            return
    raise SignatureVerificationError("the signature does not match the endpoint secret")


def construct_event(
    payload: Union[bytes, bytearray, str],
    header: Optional[str],
    secret: Union[str, Sequence[str]],
    *,
    tolerance: int = DEFAULT_TOLERANCE,
) -> Event:
    """Verifies the signature and parses the event."""
    verify_signature(payload, header, secret, tolerance=tolerance)
    data = json.loads(_bytes(payload))
    if not isinstance(data, dict):
        raise SignatureVerificationError("the body is not an event")
    return from_dict(Event, data)


def sign_payload(payload: Union[bytes, bytearray, str], secret: str, *, timestamp: Optional[int] = None) -> str:
    """A valid Billstrato-Signature header, for your own tests."""
    ts = int(time.time()) if timestamp is None else timestamp
    mac = hmac.new(secret.encode(), f"{ts}.".encode() + _bytes(payload), hashlib.sha256).hexdigest()
    return f"t={ts},v1={mac}"


EVENT_TYPES: Iterable[str] = (
    "customer.entitlements_changed",
    "customer.erased",
    "customer.merged",
    "customer.purchase_shared",
    "customer.purchase_transferred",
    "subscription.pending",
    "subscription.trial_started",
    "subscription.trial_converted",
    "subscription.activated",
    "subscription.renewed",
    "subscription.extended",
    "subscription.canceled",
    "subscription.uncanceled",
    "subscription.grace_period_entered",
    "subscription.payment_failed",
    "subscription.billing_recovered",
    "subscription.paused",
    "subscription.resumed",
    "subscription.product_changed",
    "subscription.change_scheduled",
    "subscription.change_canceled",
    "subscription.replaced",
    "subscription.duplicate",
    "subscription.expired",
    "subscription.revoked",
    "subscription.reactivated",
    "subscription.action_required",
    "subscription.trial_ending",
    "subscription.price_change_scheduled",
    "subscription.price_change_reminder",
    "subscription.price_change_pending",
    "subscription.price_change_accepted",
    "subscription.price_change_declined",
    "subscription.price_change_applied",
    "product.entitlements_changed",
    "customer.product_changed",
    "refund.requested",
    "order.pending",
    "order.paid",
    "order.partially_refunded",
    "order.refunded",
    "order.disputed",
    "order.dispute_won",
    "order.canceled",
    "order.failed",
    "order.duplicate",
    "payment.pending",
    "payment.succeeded",
    "payment.failed",
    "refund.pending",
    "refund.succeeded",
    "refund.failed",
    "chargeback.succeeded",
    "chargeback_reversal.succeeded",
    "credits.granted",
    "credits.consumed",
    "credits.deducted",
    "credits.expired",
    "checkout.completed",
    "checkout.processing",
    "checkout.expired",
    "checkout.failed",
    "discount.redeemed",
    "referral.attributed",
    "referral.rewarded",
    "legal.cancellation_received",
    "legal.withdrawal_received",
    "catalog.sync_failed",
    "webhook.test",
)
