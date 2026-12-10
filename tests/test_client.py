from __future__ import annotations

import datetime as dt

import httpx
import pytest

import billstrato
from billstrato import (
    INSUFFICIENT_CREDITS,
    APIConnectionError,
    APIError,
    Billstrato,
    ConflictError,
    InvalidRequestError,
    NotFoundError,
    PaymentRequiredError,
)

INFO = {
    "result": {
        "customer": {"id": "c1", "app_user_id": "u1", "first_seen_at": "2026-11-26T11:54:17.333226+01:00"},
        "entitlements": {"pro": {"identifier": "pro", "active": True, "expires_at": None, "source": "manual"}},
        "credits": {"coins": 7},
        "subscriptions": [{"id": "s1", "status": "active", "amount_minor": 999, "current_period_end": "2026-12-26T16:54:28.086872Z"}],
        "generated_at": "2026-11-26T10:54:17.3640060Z",
    }
}


def test_keys_and_environment(monkeypatch):
    with pytest.raises(ValueError, match="publishable"):
        Billstrato("pk_test_x")
    monkeypatch.delenv("BILLSTRATO_SECRET_KEY", raising=False)
    with pytest.raises(ValueError):
        Billstrato()
    monkeypatch.setenv("BILLSTRATO_SECRET_KEY", "sk_live_x")
    assert Billstrato().environment == "production"
    assert Billstrato("sk_test_x").environment == "sandbox"


def test_info_is_typed_and_sends_the_key(make_client):
    c, rec = make_client((200, INFO, {}))
    info = c.customers.info("u 1")
    assert info.has_entitlement("pro") and not info.has_entitlement("team")
    assert info.balance("coins") == 7 and info.balance("gems") == 0
    assert info.customer.first_seen_at.tzinfo is not None
    assert info.subscriptions[0].has_access and info.subscriptions[0].current_period_end.year == 2026
    assert info.raw["credits"] == {"coins": 7}
    r = rec.requests[0]
    assert r.headers["authorization"] == "Bearer sk_test_abc"
    assert r.url.path == "/api/v1/customers/info" and r.url.params["app_user_id"] == "u 1"
    assert "idempotency-key" not in r.headers
    assert r.headers["user-agent"].startswith("billstrato-python/")


def test_expired_entitlement_is_not_active():
    from billstrato._models import CustomerInfo, from_dict

    past = (dt.datetime.now(dt.timezone.utc) - dt.timedelta(hours=1)).isoformat()
    info = from_dict(CustomerInfo, {"entitlements": {"pro": {"active": True, "expires_at": past}}})
    assert not info.has_entitlement("pro")


def test_unknown_customer_owns_nothing(make_client):
    c, _ = make_client((404, {"error": "customer not found", "error_code": "billstrato.customer_not_found"}, {}))
    assert c.customers.has_entitlement("nobody", "pro") is False


def test_lists_answer_bare(make_client):
    c, rec = make_client((200, [{"uuid": "a", "app_user_id": "u1", "credits": {"coins": 3}}], {}), (200, {"total": 4, "anonymous": 1}, {}))
    page = c.customers.list(search="u", limit=500)
    assert page[0].id == "a" and page[0].credits["coins"] == 3
    assert rec.requests[0].url.params["max_entries"] == "200"
    assert c.customers.count() == {"total": 4, "anonymous": 1}


def test_errors_carry_code_fields_and_request_id(make_client):
    c, _ = make_client(
        (402, {"error": "The balance is 5, 10 needed", "error_code": "billstrato.insufficient_credits"}, {"x-request-id": "req-1"}),
        (400, {"error": "invalid request", "error_code": "invalid_request", "field_errors": {"delta": ["required"]}}, {}),
        (404, {"error": "nope", "error_code": "billstrato.customer_not_found"}, {}),
        (409, {"error": "x", "error_code": "billstrato.already_subscribed"}, {}),
    )
    with pytest.raises(PaymentRequiredError) as e:
        c.credits.consume("u1", "coins", 10, key="k1")
    assert e.value.code == INSUFFICIENT_CREDITS and e.value.status_code == 402 and e.value.request_id == "req-1" and not e.value.retryable
    with pytest.raises(InvalidRequestError) as e2:
        c.credits.adjust("u1", "coins", 1, key="k")
    assert e2.value.field_errors == {"delta": ["required"]}
    with pytest.raises(NotFoundError):
        c.customers.info("nobody")
    with pytest.raises(ConflictError) as e3:
        c.checkout.create("u1", [{"price_uuid": "p"}], success_url="s", cancel_url="c")
    assert e3.value.code == billstrato.ALREADY_SUBSCRIBED


def test_consume_sends_a_negative_delta_and_the_key(make_client):
    c, rec = make_client((200, {"result": {"entitlement": "coins", "balance": 90, "replayed": False}}, {}))
    b = c.credits.consume("u1", "coins", 10, key="render-1", note="image")
    assert b.balance == 90 and not b.replayed
    assert rec.body() == {"app_user_id": "u1", "entitlement": "coins", "delta": -10, "idempotency_key_body": "render-1", "note": "image"}


def test_retries_keep_the_idempotency_key(make_client):
    c, rec = make_client(
        (429, {"error": "slow down", "error_code": "rate_limited"}, {"retry-after": "1"}),
        (503, {}, {}),
        (200, {"result": {"id": "g1", "entitlement": "pro"}}, {}),
    )
    g = c.customers.grant("u1", "pro", days=7)
    keys = {r.headers["idempotency-key"] for r in rec.requests}
    assert g.id == "g1" and len(rec.requests) == 3 and len(keys) == 1 and next(iter(keys)).startswith("sdk-py-")


def test_own_idempotency_key_and_checkout_defaults(make_client):
    c, rec = make_client((200, {"result": {"id": "co", "url": "https://pay", "reused": True}}, {}))
    co = c.checkout.create("u1", [{"price_uuid": "p"}], success_url="s", cancel_url="c", idempotency_key="order-42")
    assert co.url == "https://pay" and co.reused
    assert rec.requests[0].headers["idempotency-key"] == "order-42"
    assert rec.body()["provider"] == "auto" and rec.body()["items"] == [{"price_uuid": "p", "quantity": 1}]


def test_unsafe_writes_are_not_repeated_after_a_server_error(make_client):
    c, rec = make_client((502, {}, {}), (200, {"result": {"subscription": {"id": "s"}}}, {}))
    with pytest.raises(APIError):
        c.subscriptions.extend("s", 7)
    assert len(rec.requests) == 1


def test_retries_stop(make_client):
    c, rec = make_client((500, {}, {}), (500, {}, {}), (500, {}, {}), (200, {"result": {}}, {}))
    with pytest.raises(APIError):
        c.project.context()
    assert len(rec.requests) == 3


def test_request_in_progress_is_retried(make_client):
    c, rec = make_client((409, {"error": "running", "error_code": "billstrato.request_in_progress"}, {}), (200, {"result": {"refunded_minor": 100}}, {}))
    assert c.refunds.create("t").refunded_minor == 100
    assert len(rec.requests) == 2


def test_network_errors_are_retried_for_safe_calls():
    calls = []

    def flaky(request: httpx.Request) -> httpx.Response:
        calls.append(request)
        if len(calls) == 1:
            raise httpx.ConnectError("connection dropped")
        return httpx.Response(200, json={"result": {"environment": "sandbox"}})

    c = Billstrato("sk_test_x", http_client=httpx.Client(transport=httpx.MockTransport(flaky)))
    c._sleep = lambda s: None
    assert c.project.context().environment == "sandbox" and len(calls) == 2

    calls.clear()

    def down(request: httpx.Request) -> httpx.Response:
        calls.append(request)
        raise httpx.ConnectError("down")

    c2 = Billstrato("sk_test_x", http_client=httpx.Client(transport=httpx.MockTransport(down)))
    c2._sleep = lambda s: None
    with pytest.raises(APIConnectionError):
        c2.subscriptions.extend("s", 1)
    assert len(calls) == 1  # unsafe: never repeated after a network error


def test_iter_all_walks_every_page(make_client):
    page = lambda n: (200, [{"uuid": str(i)} for i in range(n)], {})  # noqa: E731
    c, rec = make_client(page(2), page(2), page(1))
    assert len(list(c.customers.iter_all(page_size=2))) == 5
    assert rec.requests[2].url.params["entry_offset"] == "4"


def test_datetimes_are_sent_as_utc(make_client):
    c, rec = make_client((200, {"result": {"subscription": {"id": "s"}}}, {}))
    c.subscriptions.pause("s", resumes_at=dt.datetime(2027, 1, 2, 3, 4, 5))
    assert rec.body()["resumes_at"] == "2027-01-02T03:04:05Z"


def test_grant_periods_comps_and_credit_grants(make_client):
    c, rec = make_client(
        (
            200,
            {
                "result": {
                    "id": "g1",
                    "entitlement": "pro",
                    "starts_at": "2027-01-01T00:00:00Z",
                    "expires_at": "2027-02-01T00:00:00Z",
                    "status": "scheduled",
                }
            },
            {},
        ),
        (200, {"result": {"id": "c1", "product": "pro_monthly", "price_id": None, "interval": "month", "interval_count": 1, "status": "active"}}, {}),
        (200, {"result": {"id": "cg1", "entitlement": "coins", "amount": 100, "interval": "month", "mode": "top_up", "periods_booked": 1}}, {}),
        (200, {"result": {"id": "g1", "entitlement": "pro", "revoked": True}}, {}),
        (
            200,
            {
                "result": {
                    "customer": {"id": "x", "app_user_id": "u1"},
                    "grants": [{"id": "g2", "source": "comp", "comp_id": "c1", "status": "active", "editable": False}],
                    "comps": [],
                    "credit_grants": [],
                    "expiring_credits": [{"entitlement": "coins", "amount": 5, "expires_at": "2027-01-31T00:00:00Z", "lot_id": "l1"}],
                }
            },
            {},
        ),
        (200, {"result": {"entitlement": "coins", "balance": 10, "replayed": False}}, {}),
    )
    g = c.customers.grant("u1", "pro", starts_at=dt.datetime(2027, 1, 1), expires_at=dt.datetime(2027, 2, 1, tzinfo=dt.timezone.utc))
    assert g.status == "scheduled" and g.starts_at.year == 2027
    assert rec.body(0) == {"app_user_id": "u1", "entitlement": "pro", "starts_at": "2027-01-01T00:00:00Z", "expires_at": "2027-02-01T00:00:00Z"}
    assert rec.requests[0].headers["idempotency-key"]
    comp = c.customers.create_comp("u1", product="pro_monthly", idempotency_key="comp-1")
    assert comp.id == "c1" and comp.price_id is None and rec.requests[1].headers["idempotency-key"] == "comp-1"
    cg = c.credits.create_grant("u1", "coins", 100, interval="month", mode="top_up", expires_after="period")
    assert cg.mode == "top_up" and cg.periods_booked == 1 and rec.body(2)["expires_after"] == "period"
    r = c.customers.revoke_grant("g1")
    assert r.revoked and rec.body(3) == {"grant_uuid": "g1"}
    given = c.customers.grants("u1")
    assert given.grants[0].comp_id == "c1" and not given.grants[0].editable and given.expiring_credits[0].amount == 5
    assert rec.requests[4].url.params["app_user_id"] == "u1"
    c.credits.add("u1", "coins", 10, "bonus-1", expires_at=dt.datetime(2027, 3, 1))
    assert rec.body(5)["expires_at"] == "2027-03-01T00:00:00Z" and rec.body(5)["delta"] == 10


def test_context_manager_closes():
    with Billstrato("sk_test_x") as c:
        assert c.environment == "sandbox"


def test_erase_names_subscriptions(make_client):
    answer = {
        "erased": True,
        "customer_id": "c1",
        "renewals_stopped": [{"id": "s1", "provider": "stripe"}],
        "still_renewing": [{"id": "s2", "provider": "app_store"}],
    }
    c, _ = make_client((200, {"result": answer}, {}), (200, {"result": {"erased": True, "customer_id": "c1"}}, {}))
    r = c.customers.erase("u", force=True)
    assert r.erased and r.renewals_stopped[0].id == "s1" and r.still_renewing[0].provider == "app_store"
    assert c.customers.erase("u").renewals_stopped == []


def test_info_carries_receipts(make_client):
    links = {"receipt_url": "https://pay.example/r", "invoice_url": "https://pay.example/i", "invoice_pdf": ""}
    receipt = {"id": "t1", "provider": "stripe", "amount_minor": 999, "currency": "EUR", "status": "succeeded", "occurred_at": "2026-12-01T10:00:00Z"}
    result = {
        "customer": {"id": "c1", "billing_country": "DE", "tax_id": "DE123"},
        "transactions": [{"id": "t1", "kind": "charge", **links}],
        "receipts": [{**receipt, **links}],
    }
    c, _ = make_client((200, {"result": result}, {}))
    info = c.customers.info("u")
    assert info.transactions[0].receipt_url == "https://pay.example/r" and info.transactions[0].invoice_pdf == ""
    assert info.receipts[0].invoice_url == "https://pay.example/i" and info.receipts[0].occurred_at.year == 2026
    assert info.customer.billing_country == "DE" and info.customer.tax_id == "DE123"


def test_code_with_another_value_is_refused(make_client):
    c, _ = make_client((409, {"error": "The code X already exists", "error_code": "billstrato.discount_value_fixed"}, {}))
    with pytest.raises(ConflictError) as e:
        c.catalog.discounts.upsert(code="X", name="X", discount_type="percentage", percent_bps=1000)
    assert e.value.code == billstrato.DISCOUNT_VALUE_FIXED
