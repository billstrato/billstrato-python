"""The library against the API definition: every route reachable, every field known.

routes.json is generated from the server's route definitions by sdks/scripts/routes.py.
"""

from __future__ import annotations

import contextlib
import datetime as dt
import json
import pathlib
import subprocess
import sys

import pytest

ROOT = pathlib.Path(__file__).resolve().parent.parent
ROUTES = json.loads((pathlib.Path(__file__).parent / "routes.json").read_text(encoding="utf-8"))
PAGING = {"max_entries", "entry_offset"}


def every_call(c):
    now = dt.datetime.now(dt.timezone.utc)
    return [
        lambda: c.customers.info("u"),
        lambda: c.customers.upsert("u", email="e", display_name="d", country="DE", locale="de", attributes={}),
        lambda: c.customers.session("u", ttl_minutes=5),
        lambda: c.customers.grant("u", "e", days=1, starts_at=now, expires_at=now, note="n"),
        lambda: c.customers.grants("u"),
        lambda: c.customers.update_grant("g", expires_at=now, until_revoked=True, note="n"),
        lambda: c.customers.revoke_grant("g", reason="r"),
        lambda: c.customers.create_comp("u", product="p", price_id="x", starts_at=now, expires_at=now, days=1, note="n"),
        lambda: c.customers.update_comp("c", expires_at=now, until_revoked=True, note="n"),
        lambda: c.customers.revoke_comp("c", reason="r"),
        lambda: c.credits.create_grant(
            "u", "e", 1, interval="month", mode="top_up", starts_at=now, ends_at=now, expires_after="period", expires_at=now, note="n"
        ),
        lambda: c.credits.update_grant("g", amount=1, mode="add", ends_at=now, until_revoked=True, expires_after="none", expires_at=now, note="n"),
        lambda: c.credits.revoke_grant("g", reason="r"),
        lambda: c.customers.revoke("u", "e", reason="r"),
        lambda: c.customers.alias("a", "b"),
        lambda: c.customers.export("u"),
        lambda: c.customers.erase("u", force=True),
        lambda: c.customers.list(search="s"),
        lambda: c.customers.count(),
        lambda: c.credits.adjust("u", "e", 1, "k", note="n", expires_at=now),
        lambda: c.checkout.create(
            "u",
            [{"price_uuid": "p"}],
            success_url="s",
            cancel_url="c",
            provider="stripe",
            discount_code="D",
            payment_methods=["card"],
            locale="de",
            metadata={},
            eligibility_checked=True,
        ),
        lambda: c.subscriptions.cancel("s", mode="immediately", reason="r"),
        lambda: c.subscriptions.resume("s"),
        lambda: c.subscriptions.pause("s", resumes_at=now),
        lambda: c.subscriptions.extend("s", 3),
        lambda: c.subscriptions.change("s", "p", proration="prorate"),
        lambda: c.subscriptions.change("s", "p", effective="period_end"),
        lambda: c.subscriptions.manage_link("u", subscription_id="s", return_url="r", expires_in_hours=2),
        lambda: c.subscriptions.list(status="active", provider="stripe", search="s"),
        lambda: c.refunds.create("t", amount_minor=1, reason="r", revoke_access=True),
        lambda: c.orders.list(status="paid", provider="stripe", search="s"),
        lambda: c.transactions.list(kind="charge", provider="stripe", search="s"),
        lambda: c.catalog.products.upsert(
            "p",
            name="n",
            kind="subscription",
            description="d",
            image_url="https://x",
            tax_category="t",
            entitlements=[{"identifier": "e"}],
            prices=[],
            metadata={},
        ),
        lambda: c.catalog.products.archive("p"),
        lambda: c.catalog.products.list(search="s"),
        lambda: c.catalog.entitlements.upsert("e", display_name="d", description="x", kind="credits"),
        lambda: c.catalog.entitlements.delete("e"),
        lambda: c.catalog.entitlements.list(),
        lambda: c.catalog.offerings.upsert("o", name="n", packages=[{"identifier": "m", "price_uuid": "p"}], is_default=True, metadata={}),
        lambda: c.catalog.offerings.delete("o"),
        lambda: c.catalog.offerings.list(),
        lambda: c.catalog.discounts.upsert(
            "C",
            name="n",
            discount_type="fixed_amount",
            percent_bps=1,
            amount_minor=1,
            currency="EUR",
            duration="repeating",
            duration_months=1,
            product_identifier="p",
            max_redemptions=1,
            expires_at=now,
            max_per_customer=1,
            first_purchase_only=True,
        ),
        lambda: c.catalog.discounts.archive("C"),
        lambda: c.catalog.discounts.list(),
        lambda: c.catalog.store_offers.upsert(
            "C",
            store="app_store",
            kind="offer_code_pool",
            store_product_id="p",
            offer_id="o",
            base_plan_id="b",
            reference_name="r",
            custom_code="x",
            active=True,
            low_watermark=1,
            batch_size=1,
            batch_validity_days=1,
            daily_issue_cap=1,
            quarterly_budget=1,
        ),
        lambda: c.catalog.store_offers.remove("C", "play_store"),
        lambda: c.catalog.store_offers.list(),
        lambda: c.catalog.store_offers.request_codes("C", number_of_codes=5),
        lambda: c.catalog.store_offers.import_codes("C", "csv", expires_at=now),
        lambda: c.catalog.set_mapping("p", provider="app_store", external_product_id="x", external_price_id="y"),
        lambda: c.catalog.retry_sync(),
        lambda: c.catalog.preview_import("stripe"),
        lambda: c.catalog.import_prices("stripe", ["x"]),
        lambda: c.endpoints.upsert("https://x", endpoint_id="e", description="d", event_types=["order.paid"], enabled=True),
        lambda: c.endpoints.rotate("e"),
        lambda: c.endpoints.delete("e"),
        lambda: c.endpoints.test("e"),
        lambda: c.endpoints.list(),
        lambda: c.events.replay("e", endpoint_id="x"),
        lambda: c.events.reprocess("i"),
        lambda: c.events.simulate("s", app_user_id="u", product_identifier="p", provider="stripe"),
        lambda: c.events.types(),
        lambda: c.events.list(event_type="order.paid", customer_id="c"),
        lambda: c.events.inbound(provider="stripe", status="processed"),
        lambda: c.analytics.overview(days=30),
        lambda: c.analytics.series(days=30),
        lambda: c.analytics.subscriptions(days=30),
        lambda: c.analytics.providers(days=30),
        lambda: c.analytics.payment_methods(days=30),
        lambda: c.analytics.top_products(days=30),
        lambda: c.analytics.top_customers(days=30),
        lambda: c.analytics.usage(),
        lambda: c.referrals.configure(
            enabled=True, entitlement="e", referrer_credits=1, referee_credits=1, referrer_days=1, referee_days=1, max_rewards_per_referrer=1
        ),
        lambda: c.referrals.program(),
        lambda: c.referrals.attribute("u", referral_code="R", install_referrer="code=R"),
        lambda: c.legal.requests(status="open"),
        lambda: c.legal.resolve("r", "execute", note="n"),
        lambda: c.project.context(),
        lambda: c.project.setup_status(),
        lambda: c.providers.catalog(),
        lambda: c.providers.connections(),
        lambda: c.providers.verify("stripe"),
        lambda: c.providers.verify("app_store", app_id="com.example.app"),
        lambda: c.providers.set_forwarding("app_store", url="https://x", app_id="com.example.app"),
        lambda: c.catalog.products.upsert(
            "p", name="n", kind="subscription", existing_owners="keep", notify=True, remove_from_lifetime=True, requires_entitlement="pro"
        ),
        lambda: c.catalog.products.owners("p"),
        lambda: c.catalog.prices.migrate("a", "b", effective_at=now, mode="opt_in", note="n"),
        lambda: c.catalog.prices.migrations(),
        lambda: c.catalog.prices.cancel_migration("m"),
        lambda: c.subscriptions.decide_price_change("s", True),
        lambda: c.imports.start("csv", dry_run=True, send_events=True, csv="x", ids=["1"], options={}, api_key="k"),
        lambda: c.imports.get("i"),
        lambda: c.imports.list(),
        lambda: c.imports.cancel("i"),
        lambda: c.analytics.report(days=30),
        lambda: c.analytics.export_bookings(from_day="2026-01-01", to_day="2026-01-31", format="datev"),
        lambda: c.project.reset_sandbox("slug"),
        lambda: c.health.ready(),
    ]


def check(requests):
    seen = {}
    for r in requests:
        path = r.url.path.replace("/api/v1", "", 1)
        seen[(r.method, path)] = r
    errors = []
    for route in ROUTES:
        key = (route["method"], route["path"])
        r = seen.pop(key, None)
        if r is None:
            errors.append(f"no method calls {key}")
            continue
        fields = {f["name"] for f in route["fields"]}
        body = json.loads(r.content) if r.content else {}
        errors += [f"{key} sends {k!r}, which the API does not know" for k in body if k not in fields]
        errors += [f"{key} sends query {k!r}, which the API does not know" for k in r.url.params if k not in fields | PAGING]
    errors += [f"the library calls {k}, which is not in routes.json" for k in seen]
    return errors


def test_every_route_is_covered_and_every_field_exists(make_client):
    c, rec = make_client(*[(200, {"result": []}, {})] * 0)
    for call in every_call(c):
        with contextlib.suppress(Exception):  # answers are empty; only the requests matter here
            call()
    assert check(rec.requests) == []


async def test_the_async_client_covers_the_same(make_async_client):
    c, rec = make_async_client()
    for call in every_call(c):
        with contextlib.suppress(Exception):
            await call()
    assert check(rec.requests) == []


def test_async_resources_are_generated_from_the_sync_ones():
    r = subprocess.run([sys.executable, str(ROOT / "scripts" / "gen_async.py"), "--check"], capture_output=True, text=True)
    assert r.returncode == 0, r.stdout + r.stderr


@pytest.mark.parametrize("name", ["customers", "credits", "checkout", "subscriptions", "catalog", "endpoints", "events", "webhooks"])
def test_public_surface(name):
    import billstrato

    c = billstrato.Billstrato("sk_test_x")
    assert hasattr(c, name) or hasattr(billstrato, name)
