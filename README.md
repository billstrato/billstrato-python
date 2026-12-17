# billstrato-python

[![ci](https://github.com/billstrato/billstrato-python/actions/workflows/ci.yml/badge.svg)](https://github.com/billstrato/billstrato-python/actions/workflows/ci.yml) [![PyPI](https://img.shields.io/pypi/v/billstrato.svg)](https://pypi.org/project/billstrato/)

The Python library for [Billstrato](https://billstrato.com): one billing layer for Stripe, PayPal, Mollie, Klarna, the App Store and Google Play.

- Every route a secret key may call, with typed answers
- A sync client and an asyncio client with the same methods
- Safe retries on rate limits and network errors, an idempotency key on every write
- Exceptions carry the API's code: `except PaymentRequiredError as e: e.code == "billstrato.insufficient_credits"`
- Webhook signature checks and typed events
- One dependency: httpx

```sh
pip install billstrato
```

Python 3.10 or newer.

## Quickstart

```python
from billstrato import Billstrato

client = Billstrato()  # reads BILLSTRATO_SECRET_KEY, sk_test_… or sk_live_…

info = client.customers.info("user_42")
if info.has_entitlement("pro"):
    ...  # unlock
```

Ask for entitlements, never for products or prices. Then you can change prices and plans without touching code.

The secret key belongs on your server. Browsers and apps get the publishable key (`pk_`) and a customer token from your server:

```python
session = client.customers.session("user_42", ttl_minutes=60)
# send session.token to the app
```

## Credits

Only your server knows what was used, so bookings happen there. Give every booking its own key: a retry counts once, and a balance never drops below zero.

```python
from billstrato import PaymentRequiredError, INSUFFICIENT_CREDITS

try:
    balance = client.credits.consume("user_42", "coins", 5, key="render-8812", note="image render")
    print("left:", balance.balance)
except PaymentRequiredError as e:
    if e.code == INSUFFICIENT_CREDITS:
        ...  # ask the user to top up
```

## Grants, comps and credit grants

Give access or credits for free, for support cases and promotions. Every create is safe to retry.

```python
import datetime as dt

jan = dt.datetime(2027, 1, 1, tzinfo=dt.timezone.utc)
client.customers.grant("user_42", "pro", starts_at=jan, expires_at=jan + dt.timedelta(days=31))  # one entitlement for January
client.customers.create_comp("user_42", product="pro_monthly")  # a whole product, credits refilled each period
client.credits.create_grant("user_42", "coins", 100, interval="month", expires_after="period")  # 100 coins a month that lapse
given = client.customers.grants("user_42")  # grants, comps, credit grants, expiring credits
```

`update_grant`/`revoke_grant`, `update_comp`/`revoke_comp` and `credits.update_grant`/`credits.revoke_grant` change or end them. `credits.add(..., expires_at=...)` books credits that lapse.

## Checkout

```python
from billstrato import ConflictError, ALREADY_SUBSCRIBED

try:
    co = client.checkout.create(
        "user_42",
        [{"price_uuid": price_id}],
        success_url="https://example.com/thanks",
        cancel_url="https://example.com/pricing",
        provider="auto",  # or stripe, paypal, mollie, klarna
        idempotency_key="order-1001",
    )
    redirect(co.url)
except ConflictError as e:
    if e.code == ALREADY_SUBSCRIBED:
        ...  # the customer already pays for this access, maybe in another store
```

The buyer pays on the provider's own page. To let customers manage or cancel later, send them one link that leads to the right place (Stripe portal, PayPal, App Store, Google Play, or a hosted page):

```python
link = client.subscriptions.manage_link("user_42", return_url="https://example.com/account")
```

## Webhooks

Use the raw body, before any JSON parser touches it.

Flask:

```python
from billstrato import webhooks


@app.post("/billstrato/webhook")
def billstrato_webhook():
    try:
        event = webhooks.construct_event(request.get_data(), request.headers.get("Billstrato-Signature"), SECRET)
    except webhooks.SignatureVerificationError:
        return "bad signature", 400
    if event.type == "customer.entitlements_changed":
        set_access(event.data.customer.app_user_id, event.data.active)
    return "", 200
```

FastAPI:

```python
from fastapi import FastAPI, Request, HTTPException
from billstrato import webhooks


@app.post("/billstrato/webhook")
async def billstrato_webhook(request: Request):
    body = await request.body()
    try:
        event = webhooks.construct_event(body, request.headers.get("billstrato-signature"), SECRET)
    except webhooks.SignatureVerificationError:
        raise HTTPException(400, "bad signature")
    ...
    return {"ok": True}
```

Answer within 12 seconds and do slow work later. Deliveries may repeat: remember `event.id`. During a secret rotation pass both secrets as a list. In tests, sign your own payloads with `webhooks.sign_payload`.

## asyncio

```python
from billstrato import AsyncBillstrato

async with AsyncBillstrato() as client:
    info = await client.customers.info("user_42")
    async for c in client.customers.iter_all(search="@example.com"):
        print(c.app_user_id)
```

## Catalog as code

Writes are declarative: send them on every deploy.

```python
client.catalog.entitlements.upsert("pro", display_name="Pro")
client.catalog.products.upsert(
    "pro_monthly",
    name="Pro",
    kind="subscription",
    entitlements=[{"identifier": "pro"}],
    prices=[{"currency": "EUR", "amount_minor": 999, "interval": "month", "trial_days": 7}],
)
# A top-up only Pro customers can buy. Everybody else gets a ConflictError (entitlement_required_to_buy).
client.catalog.products.upsert(
    "coins_500",
    name="500 coins",
    kind="consumable",
    entitlements=[{"identifier": "coins", "credits": 500}],
    prices=[{"currency": "EUR", "amount_minor": 499}],
    requires_entitlement="pro",
)
```

## Errors and retries

Every refusal raises a `BillstratoError` subclass with `code`, `status_code`, `message`, `field_errors` and `request_id`: `InvalidRequestError` (400/422), `AuthenticationError` (401), `PaymentRequiredError` (402), `PermissionDeniedError` (403), `NotFoundError` (404), `ConflictError` (409), `RateLimitError` (429), `APIError` (5xx), `APIConnectionError` (network).

Calls are retried twice by default (`max_retries=`) on 429, 5xx and network errors, honoring `Retry-After`. Writes keep their idempotency key across retries, so they happen once. A few writes the API cannot deduplicate (extend, replay, test event, ordering offer codes) are only retried after a 429.

## Options

```python
Billstrato(
    "sk_live_…",
    timeout=10.0,
    max_retries=3,
    app_info="my-shop/1.4.0",
    base_url="http://localhost:8090/api/v1",  # a local API
    http_client=httpx.Client(proxy="http://proxy:3128"),
)
```

## Covered API

Customers (info, upsert, session, grant, revoke, grants, comps, alias, export, erase, list, count), credits (including credit grants), checkout, subscriptions (cancel, resume, pause, extend, change, manage link, list), refunds, orders, transactions, catalog (products, entitlements, offerings, discounts, store offers, mappings, sync, import), webhook endpoints, events (list, replay, reprocess, simulate, types, inbound), analytics (including the revenue report and CSV/DATEV bookings export), referrals, legal declarations, price migrations and the owner policy for product changes, imports from RevenueCat, Stripe and the stores, notification forwarding, sandbox reset, project, providers and the readiness check. Connecting providers, keys, team, data processing agreement and billing stay in the console on purpose.

A test compares the library with the API definition, so no route is left out.

## Development

```sh
pip install -e ".[dev]"
pytest
python scripts/gen_async.py   # after changing _resources.py
# against a local API with a sandbox key (full preset):
BILLSTRATO_TEST_API=http://127.0.0.1:8090/api/v1 BILLSTRATO_TEST_SECRET_KEY=sk_test_… pytest tests/test_integration.py
```

## Releasing

Releases are made by the Billstrato monorepo, which this repository mirrors: after each deploy of the API, an SDK that changed gets the next version (`pyproject.toml`, `VERSION` and `CHANGELOG.md` are updated in the release commit) and the tag `vX.Y.Z`. The `release` workflow checks that the tag matches the version, runs the tests, builds and publishes to PyPI. A version that is on PyPI already is skipped.

One-time setup, no token needed (trusted publishing): on pypi.org, *Your account → Publishing → Add a pending publisher*: project `billstrato`, owner `billstrato`, repository `billstrato-python`, workflow `release.yml`, environment `pypi`.

## License

MIT
