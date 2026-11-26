"""Against a real API when BILLSTRATO_TEST_API and BILLSTRATO_TEST_SECRET_KEY (a sandbox key, full preset) are set.

python ../scripts/bootstrap_test_key.py http://127.0.0.1:8090/api/v1 postgresql://… > .env
"""

from __future__ import annotations

import os
import time

import pytest

from billstrato import (
    INSUFFICIENT_CREDITS,
    PROVIDER_CANNOT,
    PROVIDER_NOT_CONNECTED,
    AsyncBillstrato,
    Billstrato,
    ConflictError,
    NotFoundError,
    PaymentRequiredError,
)

API = os.environ.get("BILLSTRATO_TEST_API")
KEY = os.environ.get("BILLSTRATO_TEST_SECRET_KEY")
pytestmark = pytest.mark.skipif(not (API and KEY), reason="BILLSTRATO_TEST_API and BILLSTRATO_TEST_SECRET_KEY are not set")


def test_sync_flow():
    run = f"py{time.time_ns()}"
    with Billstrato(KEY, base_url=API, app_info="integration-test/1") as c:
        ctx = c.project.context()
        assert ctx.environment == "sandbox" and ctx.project["id"]

        c.catalog.entitlements.upsert("pro", display_name="Pro")
        c.catalog.entitlements.upsert("coins", display_name="Coins", kind="credits")
        prod = c.catalog.products.upsert(
            "pro_monthly",
            name="Pro",
            kind="subscription",
            entitlements=[{"identifier": "pro"}, {"identifier": "coins", "credits": 100, "credit_policy": "reset"}],
            prices=[{"currency": "EUR", "amount_minor": 999, "interval": "month"}],
        )
        assert prod.prices and prod.prices[0].id
        c.catalog.offerings.upsert("default", name="Default", is_default=True, packages=[{"identifier": "monthly", "price_uuid": prod.prices[0].id}])
        assert c.catalog.offerings.list()[0]["packages"][0]["price_uuid"] == prod.prices[0].id

        user = run + "_user"
        c.customers.upsert(user, email=f"{user}@example.com", country="DE")
        assert not c.customers.has_entitlement(user, "pro")
        c.customers.grant(user, "pro", days=7, note="support")
        assert c.customers.has_entitlement(user, "pro")

        b = c.credits.add(user, "coins", 50, key=run + "-bonus")
        again = c.credits.add(user, "coins", 50, key=run + "-bonus")
        assert b.balance == 50 and again.balance == 50 and again.replayed
        with pytest.raises(PaymentRequiredError) as e:
            c.credits.consume(user, "coins", 500, key=run + "-too-much")
        assert e.value.code == INSUFFICIENT_CREDITS
        assert c.credits.consume(user, "coins", 20, key=run + "-render-1").balance == 30
        assert c.credits.balance(user, "coins") == 30
        s = c.customers.session(user, ttl_minutes=10)
        assert s.token and s.customer.app_user_id == user

        buyer = run + "_buyer"
        sim = c.events.simulate("subscription_started", app_user_id=buyer, product_identifier="pro_monthly")
        assert sim.customer.has_entitlement("pro") and sim.customer.subscriptions[0].status == "active"
        # Scenario subscriptions have no real provider: cancelled in the sandbox, or refused with a provider code.
        try:
            c.subscriptions.cancel(sim.customer.subscriptions[0].id)
        except ConflictError as e2:
            assert e2.code in (PROVIDER_NOT_CONNECTED, PROVIDER_CANNOT)
        subs = c.subscriptions.list(search=buyer)
        assert len(subs) == 1 and subs[0].app_user_id == buyer
        txs = list(c.transactions.iter_all(search=buyer, page_size=1))
        assert txs and all(t.app_user_id == buyer for t in txs)

        assert c.customers.count()["total"] >= 2
        assert len(c.events.types()["events"]) >= 20
        assert c.events.list(event_type="customer.entitlements_changed")
        c.analytics.overview(days=30)
        c.analytics.subscriptions(days=30)

        ep = c.endpoints.upsert(f"https://example.com/{run}", event_types=["customer.entitlements_changed"])
        assert ep.id and ep.secret
        assert any(e["uuid"] == ep.id for e in c.endpoints.list())
        c.endpoints.delete(ep.id)

        with pytest.raises(NotFoundError) as e3:
            c.customers.info(run + "_nobody")
        assert e3.value.code == "billstrato.customer_not_found" and e3.value.request_id

        assert c.customers.export(user)
        assert c.customers.erase(user).erased


async def test_async_flow():
    run = f"pya{time.time_ns()}"
    async with AsyncBillstrato(KEY, base_url=API) as c:
        await c.catalog.entitlements.upsert("pro", display_name="Pro")
        user = run + "_user"
        await c.customers.upsert(user)
        await c.customers.grant(user, "pro", days=1)
        info = await c.customers.info(user)
        assert info.has_entitlement("pro")
        seen = [x.app_user_id async for x in c.customers.iter_all(search=run, page_size=1)]
        assert seen == [user]
        assert (await c.customers.erase(user)).erased
