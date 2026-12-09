from __future__ import annotations

import time

import pytest

from billstrato import webhooks
from billstrato.webhooks import SignatureVerificationError, construct_event, sign_payload, verify_signature

EVENT = (
    '{"id":"e1","type":"customer.entitlements_changed","api_version":"2026-11-01","environment":"sandbox","project_id":"p1",'
    '"created_at":"2026-11-26T10:00:00Z","data":{"customer":{"id":"c1","app_user_id":"u1"},"active":["pro"],"granted":["pro"],"revoked":[]}}'
)


def test_round_trip_and_typed_data():
    ev = construct_event(EVENT.encode(), sign_payload(EVENT, "whsec_a"), "whsec_a")
    assert ev.id == "e1" and ev.type == "customer.entitlements_changed"
    assert ev.data.customer.app_user_id == "u1" and ev.data.active == ["pro"]
    assert ev.created_at.year == 2026


def test_failures():
    now = int(time.time())
    with pytest.raises(SignatureVerificationError, match="match"):
        verify_signature(EVENT, sign_payload(EVENT, "other"), "whsec_a")
    with pytest.raises(SignatureVerificationError, match="tolerance"):
        verify_signature(EVENT, sign_payload(EVENT, "whsec_a", timestamp=now - 600), "whsec_a")
    with pytest.raises(SignatureVerificationError, match="missing"):
        verify_signature(EVENT, None, "whsec_a")
    with pytest.raises(SignatureVerificationError):
        verify_signature(EVENT.replace('"pro"', '"team"', 1), sign_payload(EVENT, "whsec_a"), "whsec_a")


def test_rotation_with_two_signatures_and_two_secrets():
    new = sign_payload(EVENT, "new", timestamp=int(time.time()))
    old = sign_payload(EVENT, "old", timestamp=int(new.split(",")[0][2:]))
    header = new + "," + old.split(",")[1]
    verify_signature(EVENT, header, "old")
    verify_signature(EVENT, header, ["gone", "new"])


def test_matches_the_server_scheme():
    # HMAC-SHA256("secret", '1700000000.{"a":1}') as server/billstrato/sign computes it.
    want = "t=1700000000,v1=49f24e537407743fa4a0242bb63b94b9a47ee99cbbe071ccd8a22550ae411686"
    assert sign_payload('{"a":1}', "secret", timestamp=1700000000) == want
    verify_signature('{"a":1}', want, "secret", now=1700000000)


def test_event_types_list_has_the_one_to_listen_to():
    assert "customer.entitlements_changed" in webhooks.EVENT_TYPES


def _event(event_type: str, data: str) -> str:
    return (
        '{"id":"e2","type":"' + event_type + '","api_version":"2026-11-01","environment":"sandbox","project_id":"p1",'
        '"created_at":"2026-11-26T10:00:00Z","data":' + data + "}"
    )


def test_new_event_shapes():
    raw = _event("product.entitlements_changed", '{"product":{"id":"p","identifier":"pro"},"existing_owners":{"policy":"keep","subscribers":3}}')
    ev = construct_event(raw, sign_payload(raw, "s"), "s")
    assert ev.data.product_identifier == "pro" and ev.data.existing_owners["policy"] == "keep"
    raw = _event("customer.product_changed", '{"product":"pro","policy":"at_renewal","added":["team"],"removed":[]}')
    ev = construct_event(raw, sign_payload(raw, "s"), "s")
    assert ev.data.product_identifier == "pro" and ev.data.added == ["team"]
    raw = _event(
        "subscription.price_change_scheduled",
        '{"mode":"opt_in","effective_at":"2027-01-01T00:00:00Z","new_price":{"amount_minor":1299},"consent_url":"https://x"}',
    )
    ev = construct_event(raw, sign_payload(raw, "s"), "s")
    assert ev.data.mode == "opt_in" and ev.data.effective_at.year == 2027 and ev.data.consent_url == "https://x"
    raw = _event("subscription.action_required", '{"hosted_invoice_url":"https://pay","amount_minor":999,"currency":"EUR"}')
    ev = construct_event(raw, sign_payload(raw, "s"), "s")
    assert ev.data.hosted_invoice_url == "https://pay" and ev.data.amount_minor == 999
    raw = _event("legal.withdrawal_received", '{"legal_request":{"kind":"withdrawal","reference":"W-1"}}')
    ev = construct_event(raw, sign_payload(raw, "s"), "s")
    assert ev.data.legal_request["reference"] == "W-1"
    assert "credits.expired" in webhooks.EVENT_TYPES
    raw = _event("credits.expired", '{"customer":{"id":"c","app_user_id":"u"},"entitlement":"coins","delta":-5,"balance":10,"reason":"expired","lot_id":"l1"}')
    ev = construct_event(raw, sign_payload(raw, "s"), "s")
    assert ev.data.delta == -5 and ev.data.reason == "expired" and ev.data.lot_id == "l1"
    raw = _event("credits.granted", '{"entitlement":"coins","delta":100,"balance":100,"reason":"grant","grant_id":"cg1","expires_at":"2027-02-01T00:00:00Z"}')
    ev = construct_event(raw, sign_payload(raw, "s"), "s")
    assert ev.data.grant_id == "cg1" and ev.data.expires_at.month == 2


def test_export_bytes_keeps_latin1():
    from billstrato import export_bytes

    assert export_bytes({"encoding": "latin1-bytes", "content": "Umsätze"}) == "Umsätze".encode("latin-1")
    assert export_bytes({"encoding": "utf-8", "content": "Umsätze"}) == "Umsätze".encode()
