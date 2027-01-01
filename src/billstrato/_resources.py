"""Resources of the synchronous client.

_async_resources.py is generated from this file by scripts/gen_async.py: edit
here, then run `python scripts/gen_async.py`. A test checks that both agree.
"""

from __future__ import annotations

import datetime as _dt
from typing import TYPE_CHECKING, Any, Dict, Iterator, List, Optional, Sequence

from ._base import Call, clean
from ._models import (
    AttributionResult,
    Checkout,
    Comp,
    CreditBalance,
    CreditGrant,
    CustomerGrants,
    CustomerInfo,
    CustomerListItem,
    EndpointSecret,
    EraseResult,
    Grant,
    GrantResult,
    ManageLink,
    OrderListItem,
    ProductResult,
    ProjectContext,
    Refund,
    RevokedResult,
    Session,
    SimulationResult,
    Subscription,
    SubscriptionListItem,
    TestDelivery,
    TransactionListItem,
)

if TYPE_CHECKING:
    from ._client import Billstrato

JSON = Dict[str, Any]
PAGE_SIZE = 100


def _ts(v: Optional[_dt.datetime]) -> Optional[str]:
    """RFC 3339 in UTC; naive datetimes are taken as UTC."""
    if v is None:
        return None
    if v.tzinfo is None:
        v = v.replace(tzinfo=_dt.timezone.utc)
    return v.astimezone(_dt.timezone.utc).isoformat().replace("+00:00", "Z")


def _page(limit: int, offset: int, **filters: Any) -> JSON:
    return clean({"max_entries": max(1, min(limit, 200)), "entry_offset": max(0, offset), **filters})


class _Resource:
    def __init__(self, client: Billstrato) -> None:
        self._c = client


class Customers(_Resource):
    """Customers are identified by your own user id (app_user_id); unknown ids are created on first use."""

    def info(self, app_user_id: str) -> CustomerInfo:
        """What a customer owns: entitlements, credits, subscriptions, orders."""
        return self._c._request(Call("GET", "/customers/info", query={"app_user_id": app_user_id}), CustomerInfo)

    def has_entitlement(self, app_user_id: str, identifier: str) -> bool:
        """Shortcut for ``info(...).has_entitlement(identifier)``; unknown customers own nothing."""
        from ._errors import NotFoundError

        try:
            info = self.info(app_user_id)
        except NotFoundError:
            return False
        return info.has_entitlement(identifier)

    def upsert(
        self,
        app_user_id: str,
        *,
        email: Optional[str] = None,
        display_name: Optional[str] = None,
        country: Optional[str] = None,
        locale: Optional[str] = None,
        attributes: Optional[JSON] = None,
        idempotency_key: Optional[str] = None,
    ) -> CustomerInfo:
        """Creates or updates a customer."""
        body = clean({"app_user_id": app_user_id, "email": email, "display_name": display_name, "country": country, "locale": locale, "attributes": attributes})
        return self._c._request(Call("POST", "/customers/upsert", body=body, idempotency_key=idempotency_key), CustomerInfo)

    def session(self, app_user_id: str, *, ttl_minutes: Optional[int] = None, idempotency_key: Optional[str] = None) -> Session:
        """A customer token for a browser or app (with your publishable key)."""
        body = clean({"app_user_id": app_user_id, "ttl_minutes": ttl_minutes})
        return self._c._request(Call("POST", "/customers/session", body=body, idempotency_key=idempotency_key), Session)

    def grant(
        self,
        app_user_id: str,
        entitlement: str,
        *,
        days: Optional[int] = None,
        starts_at: Optional[_dt.datetime] = None,
        expires_at: Optional[_dt.datetime] = None,
        note: Optional[str] = None,
        idempotency_key: Optional[str] = None,
    ) -> GrantResult:
        """Gives an entitlement for free, until revoked unless ``days`` or ``expires_at`` is set.

        A future ``starts_at`` schedules the grant: the entitlement unlocks then.
        """
        body = clean(
            {
                "app_user_id": app_user_id,
                "entitlement": entitlement,
                "days": days,
                "starts_at": _ts(starts_at),
                "expires_at": _ts(expires_at),
                "note": note,
            }
        )
        return self._c._request(Call("POST", "/customers/grant", body=body, idempotency_key=idempotency_key), GrantResult)

    def grants(self, app_user_id: str) -> CustomerGrants:
        """Everything a customer was given: grants (with source and status), comps, credit grants and credits that lapse."""
        return self._c._request(Call("GET", "/customers/grants", query={"app_user_id": app_user_id}), CustomerGrants)

    def update_grant(
        self,
        grant_id: str,
        *,
        expires_at: Optional[_dt.datetime] = None,
        until_revoked: bool = False,
        note: Optional[str] = None,
        idempotency_key: Optional[str] = None,
    ) -> Grant:
        """Changes the end or the note of a manual or referral grant.

        An ``expires_at`` in the past ends it now; ``until_revoked=True`` removes the end. Grants from
        subscriptions, orders and comps raise ConflictError (grant_not_editable).
        """
        body = clean({"grant_uuid": grant_id, "expires_at": _ts(expires_at), "until_revoked": True if until_revoked else None, "note": note})
        return self._c._request(Call("POST", "/customers/grants/update", body=body, idempotency_key=idempotency_key), Grant)

    def revoke_grant(self, grant_id: str, *, reason: Optional[str] = None, idempotency_key: Optional[str] = None) -> RevokedResult:
        """Ends one manual or referral grant now. ``revoked`` is False when it already was."""
        body = clean({"grant_uuid": grant_id, "reason": reason})
        return self._c._request(Call("POST", "/customers/grants/revoke", body=body, idempotency_key=idempotency_key), RevokedResult)

    def create_comp(
        self,
        app_user_id: str,
        *,
        product: Optional[str] = None,
        price_id: Optional[str] = None,
        starts_at: Optional[_dt.datetime] = None,
        expires_at: Optional[_dt.datetime] = None,
        days: Optional[int] = None,
        note: Optional[str] = None,
        idempotency_key: Optional[str] = None,
    ) -> Comp:
        """Gives a catalogue product for free: its feature entitlements, and its credits each period.

        Pass ``product`` (identifier) or ``price_id`` (picks the refill interval). Until revoked unless
        ``expires_at`` or ``days`` is set. No payment, no fee.
        """
        body = clean(
            {
                "app_user_id": app_user_id,
                "product": product,
                "price_uuid": price_id,
                "starts_at": _ts(starts_at),
                "expires_at": _ts(expires_at),
                "days": days,
                "note": note,
            }
        )
        return self._c._request(Call("POST", "/customers/comps/create", body=body, idempotency_key=idempotency_key), Comp)

    def update_comp(
        self,
        comp_id: str,
        *,
        expires_at: Optional[_dt.datetime] = None,
        until_revoked: bool = False,
        note: Optional[str] = None,
        idempotency_key: Optional[str] = None,
    ) -> Comp:
        """Changes the end or the note of a comp and all its grants. An ``expires_at`` in the past ends it now."""
        body = clean({"comp_uuid": comp_id, "expires_at": _ts(expires_at), "until_revoked": True if until_revoked else None, "note": note})
        return self._c._request(Call("POST", "/customers/comps/update", body=body, idempotency_key=idempotency_key), Comp)

    def revoke_comp(self, comp_id: str, *, reason: Optional[str] = None, idempotency_key: Optional[str] = None) -> RevokedResult:
        """Ends all grants of a comp now and stops its refills. Credits already booked stay."""
        body = clean({"comp_uuid": comp_id, "reason": reason})
        return self._c._request(Call("POST", "/customers/comps/revoke", body=body, idempotency_key=idempotency_key), RevokedResult)

    def revoke(self, app_user_id: str, entitlement: str, *, reason: Optional[str] = None, idempotency_key: Optional[str] = None) -> JSON:
        """Ends the manual grants of an entitlement. Purchases are not touched."""
        body = clean({"app_user_id": app_user_id, "entitlement": entitlement, "reason": reason})
        return self._c._request(Call("POST", "/customers/revoke", body=body, idempotency_key=idempotency_key))

    def alias(self, from_app_user_id: str, to_app_user_id: str, *, idempotency_key: Optional[str] = None) -> JSON:
        """Merges an anonymous customer into an account after sign-in."""
        body = {"from_app_user_id": from_app_user_id, "to_app_user_id": to_app_user_id}
        return self._c._request(Call("POST", "/customers/alias", body=body, idempotency_key=idempotency_key))

    def export(self, app_user_id: str) -> JSON:
        """Everything stored about a customer (GDPR Art. 15 and 20)."""
        return self._c._request(Call("GET", "/customers/export", query={"app_user_id": app_user_id}))

    def erase(self, app_user_id: str, *, force: bool = False, idempotency_key: Optional[str] = None) -> EraseResult:
        """Removes personal data (GDPR Art. 17). Renewals are stopped at the provider first.

        While an App Store subscription renews the API refuses with billstrato.active_store_subscription;
        ``force=True`` erases anyway.
        """
        body = clean({"app_user_id": app_user_id, "force": True if force else None})
        return self._c._request(Call("POST", "/customers/erase", body=body, idempotency_key=idempotency_key), EraseResult)

    def list(self, *, search: Optional[str] = None, limit: int = 50, offset: int = 0) -> List[CustomerListItem]:
        """One page of customers, most recently seen first."""
        return self._c._request_list(Call("GET", "/console_customers/list", query=_page(limit, offset, search=search)), CustomerListItem)

    def iter_all(self, *, search: Optional[str] = None, page_size: int = PAGE_SIZE) -> Iterator[CustomerListItem]:
        """Every matching customer, fetched page by page."""
        offset = 0
        while True:
            page = self.list(search=search, limit=page_size, offset=offset)
            yield from page
            if len(page) < page_size:
                return
            offset += page_size

    def count(self) -> JSON:
        """Number of customers: ``{"total": …, "anonymous": …}``."""
        return self._c._request(Call("GET", "/console_customers/count"))


class Credits(_Resource):
    """Credit bookings. Give every booking its own key: a retry counts once, and a balance never drops below zero."""

    def adjust(
        self,
        app_user_id: str,
        entitlement: str,
        delta: int,
        key: str,
        *,
        note: Optional[str] = None,
        expires_at: Optional[_dt.datetime] = None,
        idempotency_key: Optional[str] = None,
    ) -> CreditBalance:
        """Books ``delta`` (positive adds, negative consumes). Overdrawing raises PaymentRequiredError (insufficient_credits).

        ``expires_at`` (only for a positive delta) lets the credits lapse: what is not spent by then expires.
        """
        body = clean(
            {"app_user_id": app_user_id, "entitlement": entitlement, "delta": delta, "idempotency_key_body": key, "note": note, "expires_at": _ts(expires_at)}
        )
        return self._c._request(Call("POST", "/customers/credits", body=body, idempotency_key=idempotency_key), CreditBalance)

    def consume(self, app_user_id: str, entitlement: str, amount: int, key: str, *, note: Optional[str] = None) -> CreditBalance:
        """Takes ``amount`` credits for the use identified by ``key``, e.g. the id of a generated image."""
        return self.adjust(app_user_id, entitlement, -abs(amount), key, note=note)

    def add(
        self, app_user_id: str, entitlement: str, amount: int, key: str, *, note: Optional[str] = None, expires_at: Optional[_dt.datetime] = None
    ) -> CreditBalance:
        """Books ``amount`` credits, e.g. a bonus or a support credit, lapsing at ``expires_at`` if given."""
        return self.adjust(app_user_id, entitlement, abs(amount), key, note=note, expires_at=expires_at)

    def create_grant(
        self,
        app_user_id: str,
        entitlement: str,
        amount: int,
        *,
        interval: Optional[str] = None,
        mode: Optional[str] = None,
        starts_at: Optional[_dt.datetime] = None,
        ends_at: Optional[_dt.datetime] = None,
        expires_after: Optional[str] = None,
        expires_at: Optional[_dt.datetime] = None,
        note: Optional[str] = None,
        idempotency_key: Optional[str] = None,
    ) -> CreditGrant:
        """Books credits automatically: ``interval`` "once" (default), "day", "week", "month" or "year".

        ``mode`` "add" (default) books ``amount`` each period, "top_up" raises the balance to ``amount``.
        ``expires_after`` ("period" or a length like "30d", "2w", "3m", "1y") or ``expires_at`` lets bookings lapse.
        """
        body = clean(
            {
                "app_user_id": app_user_id,
                "entitlement": entitlement,
                "amount": amount,
                "interval": interval,
                "mode": mode,
                "starts_at": _ts(starts_at),
                "ends_at": _ts(ends_at),
                "expires_after": expires_after,
                "expires_at": _ts(expires_at),
                "note": note,
            }
        )
        return self._c._request(Call("POST", "/customers/credit_grants/create", body=body, idempotency_key=idempotency_key), CreditGrant)

    def update_grant(
        self,
        credit_grant_id: str,
        *,
        amount: Optional[int] = None,
        mode: Optional[str] = None,
        ends_at: Optional[_dt.datetime] = None,
        until_revoked: bool = False,
        expires_after: Optional[str] = None,
        expires_at: Optional[_dt.datetime] = None,
        note: Optional[str] = None,
        idempotency_key: Optional[str] = None,
    ) -> CreditGrant:
        """Changes a credit grant from its next booking on; bookings already made keep their amount and expiry.

        ``expires_after="none"`` removes the lapse; ``until_revoked=True`` removes the end.
        """
        body = clean(
            {
                "credit_grant_uuid": credit_grant_id,
                "amount": amount,
                "mode": mode,
                "ends_at": _ts(ends_at),
                "until_revoked": True if until_revoked else None,
                "expires_after": expires_after,
                "expires_at": _ts(expires_at),
                "note": note,
            }
        )
        return self._c._request(Call("POST", "/customers/credit_grants/update", body=body, idempotency_key=idempotency_key), CreditGrant)

    def revoke_grant(self, credit_grant_id: str, *, reason: Optional[str] = None, idempotency_key: Optional[str] = None) -> RevokedResult:
        """Stops further bookings. Credits already booked stay and lapse as booked."""
        body = clean({"credit_grant_uuid": credit_grant_id, "reason": reason})
        return self._c._request(Call("POST", "/customers/credit_grants/revoke", body=body, idempotency_key=idempotency_key), RevokedResult)

    def balance(self, app_user_id: str, entitlement: str) -> int:
        """The current balance of one credit entitlement."""
        return self._c.customers.info(app_user_id).balance(entitlement)


class CheckoutSessions(_Resource):
    """Hosted checkouts: the buyer pays on the provider's own page."""

    def create(
        self,
        app_user_id: str,
        items: Sequence[JSON],
        *,
        success_url: str,
        cancel_url: str,
        provider: str = "auto",
        discount_code: Optional[str] = None,
        payment_methods: Optional[Sequence[str]] = None,
        locale: Optional[str] = None,
        metadata: Optional[JSON] = None,
        eligibility_checked: Optional[bool] = None,
        idempotency_key: Optional[str] = None,
    ) -> Checkout:
        """Starts a hosted checkout and returns its URL.

        ``items`` are catalog prices ``{"price_uuid": …, "quantity": 1}`` or, for one-time sales,
        ``{"name": …, "amount_minor": …, "currency": …}``. An identical open checkout is returned again
        (``reused``). A second subscription for paid access raises ConflictError (already_subscribed).
        ``eligibility_checked=True`` says that your server has checked itself that the customer may buy
        products with ``requires_entitlement``, for example because it gave them the plan.
        """
        lines = [dict(i) for i in items]
        for line in lines:
            if "price_uuid" in line:
                line.setdefault("quantity", 1)
        body = clean(
            {
                "app_user_id": app_user_id,
                "provider": provider,
                "items": lines,
                "success_url": success_url,
                "cancel_url": cancel_url,
                "discount_code": discount_code,
                "payment_methods": list(payment_methods) if payment_methods is not None else None,
                "locale": locale,
                "metadata": metadata,
                "eligibility_checked": eligibility_checked,
            }
        )
        return self._c._request(Call("POST", "/checkout/create", body=body, idempotency_key=idempotency_key), Checkout)


class Subscriptions(_Resource):
    """Changes happen at the provider that bills the subscription."""

    def _action(self, path: str, body: JSON, unsafe: bool, idempotency_key: Optional[str]) -> Subscription:
        out = self._c._request(Call("POST", path, body=body, unsafe=unsafe, idempotency_key=idempotency_key))
        from ._models import from_dict

        data = dict(out.get("subscription", {})) if isinstance(out, dict) else {}
        if isinstance(out, dict) and out.get("approval_url"):
            data["approval_url"] = out["approval_url"]  # PayPal: the customer approves the plan change there
        return from_dict(Subscription, data)

    def cancel(self, subscription_id: str, *, mode: str = "at_period_end", reason: Optional[str] = None, idempotency_key: Optional[str] = None) -> Subscription:
        """Cancels at the period end (default) or ``mode="immediately"``."""
        return self._action("/subscriptions/cancel", clean({"subscription_uuid": subscription_id, "mode": mode, "reason": reason}), False, idempotency_key)

    def resume(self, subscription_id: str, *, idempotency_key: Optional[str] = None) -> Subscription:
        """Undoes a cancellation at period end, or a pause."""
        return self._action("/subscriptions/resume", {"subscription_uuid": subscription_id}, False, idempotency_key)

    def pause(self, subscription_id: str, *, resumes_at: Optional[_dt.datetime] = None, idempotency_key: Optional[str] = None) -> Subscription:
        """Stops collection, until ``resumes_at`` if given."""
        return self._action("/subscriptions/pause", clean({"subscription_uuid": subscription_id, "resumes_at": _ts(resumes_at)}), False, idempotency_key)

    def extend(self, subscription_id: str, days: int, *, idempotency_key: Optional[str] = None) -> Subscription:
        """Gives free days. Not retried after a network error: a second call would extend twice."""
        return self._action("/subscriptions/extend", {"subscription_uuid": subscription_id, "days": days}, True, idempotency_key)

    def change(
        self, subscription_id: str, price_id: str, *, proration: Optional[str] = None, effective: Optional[str] = None, idempotency_key: Optional[str] = None
    ) -> Subscription:
        """Moves to another price. ``proration`` is "prorate" or "none". ``effective="period_end"`` waits for the end of
        the paid period (a downgrade; shown as ``pending_price_id`` until then); the current price drops a scheduled change."""
        body = clean({"subscription_uuid": subscription_id, "price_uuid": price_id, "proration": proration, "effective": effective})
        return self._action("/subscriptions/change", body, False, idempotency_key)

    def manage_link(
        self,
        app_user_id: str,
        *,
        subscription_id: Optional[str] = None,
        return_url: Optional[str] = None,
        expires_in_hours: Optional[int] = None,
        idempotency_key: Optional[str] = None,
    ) -> ManageLink:
        """One signed link to where the customer manages or cancels: Stripe portal, PayPal, App Store, Google Play or a hosted page."""
        body = clean({"app_user_id": app_user_id, "subscription_uuid": subscription_id, "return_url": return_url, "expires_in_hours": expires_in_hours})
        return self._c._request(Call("POST", "/subscriptions/manage_link", body=body, idempotency_key=idempotency_key), ManageLink)

    def decide_price_change(self, subscription_id: str, accept: bool, *, idempotency_key: Optional[str] = None) -> JSON:
        """Records the customer's answer to an opt-in price increase collected in your app. A no ends the subscription with the paid period."""
        body = {"subscription_uuid": subscription_id, "accept": accept}
        return self._c._request(Call("POST", "/subscriptions/price_change/decide", body=body, idempotency_key=idempotency_key))

    def list(
        self, *, status: Optional[str] = None, provider: Optional[str] = None, search: Optional[str] = None, limit: int = 50, offset: int = 0
    ) -> List[SubscriptionListItem]:
        """One page of subscriptions."""
        q = _page(limit, offset, status=status, provider=provider, search=search)
        return self._c._request_list(Call("GET", "/console_commerce/subscriptions", query=q), SubscriptionListItem)

    def iter_all(
        self, *, status: Optional[str] = None, provider: Optional[str] = None, search: Optional[str] = None, page_size: int = PAGE_SIZE
    ) -> Iterator[SubscriptionListItem]:
        """Every matching subscription, fetched page by page."""
        offset = 0
        while True:
            page = self.list(status=status, provider=provider, search=search, limit=page_size, offset=offset)
            yield from page
            if len(page) < page_size:
                return
            offset += page_size


class Refunds(_Resource):
    def create(
        self,
        transaction_id: str,
        *,
        amount_minor: Optional[int] = None,
        reason: Optional[str] = None,
        revoke_access: Optional[bool] = None,
        idempotency_key: Optional[str] = None,
    ) -> Refund:
        """Refunds a charge in full or in part. Retries reuse the key, so the refund happens once."""
        body = clean({"transaction_uuid": transaction_id, "amount_minor": amount_minor, "reason": reason, "revoke_access": revoke_access})
        return self._c._request(Call("POST", "/refunds/create", body=body, idempotency_key=idempotency_key), Refund)


class Orders(_Resource):
    def list(
        self, *, status: Optional[str] = None, provider: Optional[str] = None, search: Optional[str] = None, limit: int = 50, offset: int = 0
    ) -> List[OrderListItem]:
        """One page of one-time purchases."""
        q = _page(limit, offset, status=status, provider=provider, search=search)
        return self._c._request_list(Call("GET", "/console_commerce/orders", query=q), OrderListItem)


class Transactions(_Resource):
    def list(
        self, *, kind: Optional[str] = None, provider: Optional[str] = None, search: Optional[str] = None, limit: int = 50, offset: int = 0
    ) -> List[TransactionListItem]:
        """One page of money movements (charge, refund, chargeback, chargeback_reversal)."""
        q = _page(limit, offset, kind=kind, provider=provider, search=search)
        return self._c._request_list(Call("GET", "/console_commerce/transactions", query=q), TransactionListItem)

    def iter_all(
        self, *, kind: Optional[str] = None, provider: Optional[str] = None, search: Optional[str] = None, page_size: int = PAGE_SIZE
    ) -> Iterator[TransactionListItem]:
        """Every matching transaction, fetched page by page."""
        offset = 0
        while True:
            page = self.list(kind=kind, provider=provider, search=search, limit=page_size, offset=offset)
            yield from page
            if len(page) < page_size:
                return
            offset += page_size


class Products(_Resource):
    def upsert(
        self,
        identifier: str,
        *,
        name: str,
        kind: str,
        description: Optional[str] = None,
        image_url: Optional[str] = None,
        tax_category: Optional[str] = None,
        entitlements: Optional[Sequence[JSON]] = None,
        prices: Optional[Sequence[JSON]] = None,
        metadata: Optional[JSON] = None,
        existing_owners: Optional[str] = None,
        notify: Optional[bool] = None,
        remove_from_lifetime: Optional[bool] = None,
        requires_entitlement: Optional[str] = None,
        idempotency_key: Optional[str] = None,
    ) -> ProductResult:
        """Creates or updates a product and mirrors it to every connected provider. Declarative: send it on every deploy.

        ``kind`` is subscription, consumable, non_consumable or physical. ``prices``:
        ``{"currency": "EUR", "amount_minor": 999, "interval": "month", "trial_days": 7}``.
        ``entitlements``: ``{"identifier": "pro"}`` or credits ``{"identifier": "coins", "credits": 100,
        "credit_policy": "reset_plan", "credit_interval": "month"}``. A refill adds to the balance (``accumulate``,
        the default), starts from zero with bought top-ups included (``reset``), or takes back only what is left of
        the plan's own credits (``reset_plan``).

        When the entitlements change, ``existing_owners`` decides what owners get: ``apply_now`` (default),
        ``at_renewal`` or ``keep``. ``notify`` emits customer.product_changed per affected owner;
        ``remove_from_lifetime`` also takes removed entitlements from one-time buyers.

        ``requires_entitlement="pro"`` lets only customers who hold pro buy the product (a credit top-up); others
        get ConflictError (entitlement_required_to_buy) at the checkout. Omit it to keep the rule, ``""`` removes it.
        """
        body = clean(
            {
                "identifier": identifier,
                "name": name,
                "kind": kind,
                "description": description,
                "image_url": image_url,
                "tax_category": tax_category,
                "entitlements": list(entitlements) if entitlements is not None else None,
                "prices": list(prices) if prices is not None else None,
                "metadata": metadata,
                "existing_owners": existing_owners,
                "notify": notify,
                "remove_from_lifetime": remove_from_lifetime,
                "requires_entitlement": requires_entitlement,
            }
        )
        return self._c._request(Call("POST", "/catalog/products/upsert", body=body, idempotency_key=idempotency_key), ProductResult)

    def archive(self, identifier: str, *, idempotency_key: Optional[str] = None) -> JSON:
        """Stops selling a product. Owners keep it."""
        return self._c._request(Call("POST", "/catalog/products/archive", body={"identifier": identifier}, idempotency_key=idempotency_key))

    def owners(self, identifier: str) -> JSON:
        """How many subscribers and lifetime buyers own a product, before you change it."""
        return self._c._request(Call("GET", "/catalog/products/owners", query={"identifier": identifier}))

    def list(self, *, search: Optional[str] = None, limit: int = 50, offset: int = 0) -> List[JSON]:
        """Products with prices and sync state."""
        return self._c._request(Call("GET", "/console_catalog/products", query=_page(limit, offset, search=search)))


class Entitlements(_Resource):
    def upsert(
        self,
        identifier: str,
        *,
        display_name: str,
        description: Optional[str] = None,
        kind: Optional[str] = None,
        idempotency_key: Optional[str] = None,
    ) -> JSON:
        """Creates or updates an entitlement. ``kind`` is feature (default) or credits."""
        body = clean({"identifier": identifier, "display_name": display_name, "description": description, "kind": kind})
        return self._c._request(Call("POST", "/catalog/entitlements/upsert", body=body, idempotency_key=idempotency_key))

    def delete(self, identifier: str, *, idempotency_key: Optional[str] = None) -> JSON:
        """Deletes an entitlement no product grants."""
        return self._c._request(Call("POST", "/catalog/entitlements/delete", body={"identifier": identifier}, idempotency_key=idempotency_key))

    def list(self) -> List[JSON]:
        return self._c._request(Call("GET", "/console_catalog/entitlements"))


class Offerings(_Resource):
    def upsert(
        self,
        identifier: str,
        *,
        name: str,
        packages: Sequence[JSON],
        is_default: Optional[bool] = None,
        metadata: Optional[JSON] = None,
        idempotency_key: Optional[str] = None,
    ) -> JSON:
        """Creates or updates an offering. ``packages``: ``[{"identifier": "monthly", "price_uuid": …}]``."""
        body = clean({"identifier": identifier, "name": name, "packages": list(packages), "is_default": is_default, "metadata": metadata})
        return self._c._request(Call("POST", "/catalog/offerings/upsert", body=body, idempotency_key=idempotency_key))

    def delete(self, identifier: str, *, idempotency_key: Optional[str] = None) -> JSON:
        return self._c._request(Call("POST", "/catalog/offerings/delete", body={"identifier": identifier}, idempotency_key=idempotency_key))

    def list(self) -> List[JSON]:
        return self._c._request(Call("GET", "/console_catalog/offerings"))


class Discounts(_Resource):
    def upsert(
        self,
        code: str,
        *,
        name: str,
        discount_type: str,
        percent_bps: Optional[int] = None,
        amount_minor: Optional[int] = None,
        currency: Optional[str] = None,
        duration: Optional[str] = None,
        duration_months: Optional[int] = None,
        product_identifier: Optional[str] = None,
        max_redemptions: Optional[int] = None,
        expires_at: Optional[_dt.datetime] = None,
        max_per_customer: Optional[int] = None,
        first_purchase_only: Optional[bool] = None,
        idempotency_key: Optional[str] = None,
    ) -> JSON:
        """Creates a promotion code. ``discount_type`` is percentage (``percent_bps``, 2000 = 20 %) or fixed_amount."""
        body = clean(
            {
                "code": code,
                "name": name,
                "discount_type": discount_type,
                "percent_bps": percent_bps,
                "amount_minor": amount_minor,
                "currency": currency,
                "duration": duration,
                "duration_months": duration_months,
                "product_identifier": product_identifier,
                "max_redemptions": max_redemptions,
                "expires_at": _ts(expires_at),
                "max_per_customer": max_per_customer,
                "first_purchase_only": first_purchase_only,
            }
        )
        return self._c._request(Call("POST", "/catalog/discounts/upsert", body=body, idempotency_key=idempotency_key))

    def archive(self, code: str, *, idempotency_key: Optional[str] = None) -> JSON:
        return self._c._request(Call("POST", "/catalog/discounts/archive", body={"code": code}, idempotency_key=idempotency_key))

    def list(self) -> List[JSON]:
        return self._c._request(Call("GET", "/console_catalog/discounts"))


class StoreOffers(_Resource):
    """Promotion codes in the App Store and Google Play."""

    def upsert(
        self,
        code: str,
        *,
        store: str,
        kind: str,
        store_product_id: str,
        offer_id: Optional[str] = None,
        base_plan_id: Optional[str] = None,
        reference_name: Optional[str] = None,
        custom_code: Optional[str] = None,
        active: Optional[bool] = None,
        low_watermark: Optional[int] = None,
        batch_size: Optional[int] = None,
        batch_validity_days: Optional[int] = None,
        daily_issue_cap: Optional[int] = None,
        quarterly_budget: Optional[int] = None,
        idempotency_key: Optional[str] = None,
    ) -> JSON:
        """Links a code to a store offer. ``kind``: offer_code_pool, custom_offer_code, promotional_offer, developer_offer."""
        body = clean(
            {
                "code": code,
                "store": store,
                "kind": kind,
                "store_product_id": store_product_id,
                "offer_id": offer_id,
                "base_plan_id": base_plan_id,
                "reference_name": reference_name,
                "custom_code": custom_code,
                "active": active,
                "low_watermark": low_watermark,
                "batch_size": batch_size,
                "batch_validity_days": batch_validity_days,
                "daily_issue_cap": daily_issue_cap,
                "quarterly_budget": quarterly_budget,
            }
        )
        return self._c._request(Call("POST", "/catalog/discounts/store_offers/upsert", body=body, idempotency_key=idempotency_key))

    def remove(self, code: str, store: str, *, idempotency_key: Optional[str] = None) -> JSON:
        body = {"code": code, "store": store}
        return self._c._request(Call("POST", "/catalog/discounts/store_offers/remove", body=body, idempotency_key=idempotency_key))

    def list(self) -> List[JSON]:
        """Store offers with their offer code stock (never the codes)."""
        return self._c._request(Call("GET", "/catalog/discounts/store_offers"))

    def request_codes(self, code: str, *, number_of_codes: Optional[int] = None, idempotency_key: Optional[str] = None) -> JSON:
        """Orders one-time-use offer codes from App Store Connect now. Not retried after a network error."""
        body = clean({"code": code, "number_of_codes": number_of_codes})
        return self._c._request(Call("POST", "/catalog/discounts/store_offers/request_codes", body=body, unsafe=True, idempotency_key=idempotency_key))

    def import_codes(self, code: str, csv: str, *, expires_at: _dt.datetime, idempotency_key: Optional[str] = None) -> JSON:
        """Adds offer codes from the CSV file App Store Connect gives out."""
        body = {"code": code, "csv": csv, "expires_at": _ts(expires_at)}
        return self._c._request(Call("POST", "/catalog/discounts/store_offers/import_codes", body=body, idempotency_key=idempotency_key))


class Prices(_Resource):
    """Moving existing subscribers to another price, with notice and, for increases, consent."""

    def migrate(
        self,
        from_price_id: str,
        to_price_id: str,
        *,
        effective_at: _dt.datetime,
        mode: Optional[str] = None,
        note: Optional[str] = None,
        idempotency_key: Optional[str] = None,
    ) -> JSON:
        """Schedules the move (at least 30 days ahead, same currency and period).

        ``mode`` is ``notify`` or ``opt_in`` (required for increases: without a yes the subscription ends with the
        paid period). Each subscription gets subscription.price_change_scheduled, with ``consent_url`` for opt_in.
        """
        body = clean({"from_price_uuid": from_price_id, "to_price_uuid": to_price_id, "mode": mode, "effective_at": _ts(effective_at), "note": note})
        return self._c._request(Call("POST", "/catalog/prices/migrate", body=body, idempotency_key=idempotency_key))

    def migrations(self) -> List[JSON]:
        """Every price migration of the project."""
        out = self._c._request(Call("GET", "/catalog/prices/migrations"))
        return list(out.get("migrations", [])) if isinstance(out, dict) else []

    def cancel_migration(self, migration_id: str, *, idempotency_key: Optional[str] = None) -> JSON:
        """Stops a migration that has not run yet. Store migrations already handed to Google or Apple stay."""
        return self._c._request(Call("POST", "/catalog/prices/migrations/cancel", body={"migration_uuid": migration_id}, idempotency_key=idempotency_key))


class Catalog(_Resource):
    """What you sell. Writes are declarative: send them on every deploy."""

    def __init__(self, client: Billstrato) -> None:
        super().__init__(client)
        self.products = Products(client)
        self.entitlements = Entitlements(client)
        self.offerings = Offerings(client)
        self.discounts = Discounts(client)
        self.store_offers = StoreOffers(client)
        self.prices = Prices(client)

    def set_mapping(
        self,
        price_id: str,
        *,
        provider: str,
        external_product_id: str,
        external_price_id: Optional[str] = None,
        idempotency_key: Optional[str] = None,
    ) -> JSON:
        """Links a price to a product that already exists at a provider, e.g. an App Store product id."""
        body = clean({"price_uuid": price_id, "provider": provider, "external_product_id": external_product_id, "external_price_id": external_price_id})
        return self._c._request(Call("POST", "/catalog/mappings/set", body=body, idempotency_key=idempotency_key))

    def retry_sync(self, *, idempotency_key: Optional[str] = None) -> JSON:
        return self._c._request(Call("POST", "/catalog/sync/retry", body={}, idempotency_key=idempotency_key))

    def preview_import(self, provider: str) -> JSON:
        return self._c._request(Call("GET", "/catalog/import/preview", query={"provider": provider}))

    def import_prices(self, provider: str, external_price_ids: Sequence[str], *, idempotency_key: Optional[str] = None) -> JSON:
        body = {"provider": provider, "external_price_ids": list(external_price_ids)}
        return self._c._request(Call("POST", "/catalog/import", body=body, idempotency_key=idempotency_key))


class Endpoints(_Resource):
    """Where Billstrato sends events."""

    def upsert(
        self,
        url: str,
        *,
        endpoint_id: Optional[str] = None,
        description: Optional[str] = None,
        event_types: Optional[Sequence[str]] = None,
        enabled: Optional[bool] = None,
        idempotency_key: Optional[str] = None,
    ) -> EndpointSecret:
        """Creates (no ``endpoint_id``) or updates an endpoint. A new endpoint's ``secret`` is in this answer only."""
        body = clean(
            {
                "url": url,
                "endpoint_uuid": endpoint_id,
                "description": description,
                "event_types": list(event_types) if event_types is not None else None,
                "enabled": enabled,
            }
        )
        return self._c._request(Call("POST", "/endpoints/upsert", body=body, idempotency_key=idempotency_key), EndpointSecret)

    def rotate(self, endpoint_id: str, *, idempotency_key: Optional[str] = None) -> EndpointSecret:
        """New signing secret; both sign for 24 hours."""
        call = Call("POST", "/endpoints/rotate", body={"endpoint_uuid": endpoint_id}, unsafe=True, idempotency_key=idempotency_key)
        return self._c._request(call, EndpointSecret)

    def delete(self, endpoint_id: str, *, idempotency_key: Optional[str] = None) -> JSON:
        return self._c._request(Call("POST", "/endpoints/delete", body={"endpoint_uuid": endpoint_id}, idempotency_key=idempotency_key))

    def test(self, endpoint_id: str, *, idempotency_key: Optional[str] = None) -> TestDelivery:
        """Sends a signed test event now and reports the answer."""
        call = Call("POST", "/endpoints/test", body={"endpoint_uuid": endpoint_id}, unsafe=True, idempotency_key=idempotency_key)
        return self._c._request(call, TestDelivery)

    def list(self) -> List[JSON]:
        """Every endpoint, without secrets."""
        return self._c._request(Call("GET", "/console_webhooks/endpoints"))


class Events(_Resource):
    def replay(self, event_id: str, *, endpoint_id: Optional[str] = None, idempotency_key: Optional[str] = None) -> JSON:
        """Sends an event again. Not retried after a network error."""
        body = clean({"event_uuid": event_id, "endpoint_uuid": endpoint_id})
        return self._c._request(Call("POST", "/events/replay", body=body, unsafe=True, idempotency_key=idempotency_key))

    def reprocess(self, inbound_event_id: str, *, idempotency_key: Optional[str] = None) -> JSON:
        """Processes a stored provider webhook again."""
        return self._c._request(Call("POST", "/events/reprocess", body={"inbound_event_uuid": inbound_event_id}, idempotency_key=idempotency_key))

    def simulate(
        self,
        scenario: str,
        *,
        app_user_id: Optional[str] = None,
        product_identifier: Optional[str] = None,
        provider: Optional[str] = None,
        idempotency_key: Optional[str] = None,
    ) -> SimulationResult:
        """Plays a purchase scenario in the sandbox: real events and webhooks, no money."""
        body = clean({"scenario": scenario, "app_user_id": app_user_id, "product_identifier": product_identifier, "provider": provider})
        return self._c._request(Call("POST", "/events/simulate", body=body, unsafe=True, idempotency_key=idempotency_key), SimulationResult)

    def types(self) -> JSON:
        """Every event type and sandbox scenario."""
        return self._c._request(Call("GET", "/events/types"))

    def list(self, *, event_type: Optional[str] = None, customer_id: Optional[str] = None, limit: int = 50, offset: int = 0) -> List[JSON]:
        """One page of sent events with their deliveries."""
        q = _page(limit, offset, event_type=event_type, customer_uuid=customer_id)
        return self._c._request(Call("GET", "/console_webhooks/events", query=q))

    def inbound(self, *, provider: Optional[str] = None, status: Optional[str] = None, limit: int = 50, offset: int = 0) -> List[JSON]:
        """One page of webhooks the providers sent."""
        return self._c._request(Call("GET", "/console_webhooks/inbound", query=_page(limit, offset, provider=provider, status=status)))


class Analytics(_Resource):
    def overview(self, *, days: int = 30) -> List[JSON]:
        """Recurring and net revenue per currency."""
        return self._c._request(Call("GET", "/console_analytics/overview", query={"days": days}))

    def series(self, *, days: int = 30) -> List[JSON]:
        """Net revenue per day and provider."""
        return self._c._request(Call("GET", "/console_analytics/series", query={"days": days}))

    def subscriptions(self, *, days: int = 30) -> JSON:
        """Active, trialing, at risk, churned."""
        return self._c._request(Call("GET", "/console_analytics/subscriptions", query={"days": days}))

    def providers(self, *, days: int = 30) -> List[JSON]:
        """Revenue by provider."""
        return self._c._request(Call("GET", "/console_analytics/providers", query={"days": days}))

    def payment_methods(self, *, days: int = 30) -> List[JSON]:
        """What buyers paid with: ``payment_method``, ``currency``, ``amount_minor``, ``payments``."""
        return self._c._request(Call("GET", "/console_analytics/payment_methods", query={"days": days}))

    def top_products(self, *, days: int = 30) -> List[JSON]:
        """The five products with the highest net revenue per currency."""
        return self._c._request(Call("GET", "/console_analytics/top_products", query={"days": days}))

    def top_customers(self, *, days: int = 30) -> List[JSON]:
        """The five customers with the highest net revenue per currency. It names people: the key needs to read payments."""
        return self._c._request(Call("GET", "/console_commerce/top_customers", query={"days": days}))

    def report(self, *, days: int = 30) -> JSON:
        """Revenue, MRR, churn, trial conversion and cohorts in the reporting currency (1 to 400 days)."""
        return self._c._request(Call("GET", "/analytics/report", query={"days": days}))

    def export_bookings(self, *, from_day: str, to_day: str, format: str = "csv") -> JSON:
        """Transactions of a period (days as YYYY-MM-DD, at most a year) as ``csv`` or ``datev`` (Buchungsstapel).

        Write ``billstrato.export_bytes(result)`` to disk: DATEV files are Latin-1.
        """
        return self._c._request(Call("GET", "/analytics/export", query={"from": from_day, "to": to_day, "format": format}))

    def usage(self) -> List[JSON]:
        """Tracked production revenue and the Billstrato fee per month."""
        return self._c._request(Call("GET", "/console_analytics/usage"))


class Referrals(_Resource):
    def configure(
        self,
        *,
        enabled: bool,
        entitlement: Optional[str] = None,
        referrer_credits: Optional[int] = None,
        referee_credits: Optional[int] = None,
        referrer_days: Optional[int] = None,
        referee_days: Optional[int] = None,
        max_rewards_per_referrer: Optional[int] = None,
        idempotency_key: Optional[str] = None,
    ) -> JSON:
        """Sets the referral rewards."""
        body = clean(
            {
                "enabled": enabled,
                "entitlement": entitlement,
                "referrer_credits": referrer_credits,
                "referee_credits": referee_credits,
                "referrer_days": referrer_days,
                "referee_days": referee_days,
                "max_rewards_per_referrer": max_rewards_per_referrer,
            }
        )
        return self._c._request(Call("POST", "/referrals/program", body=body, idempotency_key=idempotency_key))

    def program(self) -> Optional[JSON]:
        """The referral setup with its counts, or None."""
        rows = self._c._request(Call("GET", "/console_legal/referral_program"))
        return rows[0] if rows else None

    def attribute(
        self,
        app_user_id: str,
        *,
        referral_code: Optional[str] = None,
        install_referrer: Optional[str] = None,
        idempotency_key: Optional[str] = None,
    ) -> AttributionResult:
        """Records who referred a customer. Pass the raw Google Play install referrer as ``install_referrer``."""
        body = clean({"app_user_id": app_user_id, "referral_code": referral_code, "install_referrer": install_referrer})
        return self._c._request(Call("POST", "/referrals/attribute", body=body, idempotency_key=idempotency_key), AttributionResult)


class Legal(_Resource):
    """Cancellation (§ 312k BGB) and withdrawal declarations from the hosted pages."""

    def requests(self, *, status: Optional[str] = None, limit: int = 50, offset: int = 0) -> List[JSON]:
        return self._c._request(Call("GET", "/console_legal/requests", query=_page(limit, offset, status=status)))

    def resolve(self, request_id: str, action: str, *, note: Optional[str] = None, idempotency_key: Optional[str] = None) -> JSON:
        """``action`` is execute or reject."""
        body = clean({"request_uuid": request_id, "action": action, "note": note})
        return self._c._request(Call("POST", "/legal/resolve", body=body, idempotency_key=idempotency_key))


class Project(_Resource):
    def context(self) -> ProjectContext:
        """Project, environment and rights of the key."""
        return self._c._request(Call("GET", "/project/context"), ProjectContext)

    def setup_status(self) -> JSON:
        return self._c._request(Call("GET", "/console_setup/status"))

    def reset_sandbox(self, confirm: str) -> JSON:
        """Deletes every sandbox customer, event and booking. Catalog and connections stay. ``confirm`` is the project's slug."""
        return self._c._request(Call("POST", "/projects/sandbox/reset", body={"confirm": confirm}, unsafe=True))


class Providers(_Resource):
    """Connecting happens in the console on purpose: credentials never travel through your code."""

    def catalog(self) -> JSON:
        """Every supported provider with its capabilities."""
        return self._c._request(Call("GET", "/providers/catalog"))

    def connections(self) -> List[JSON]:
        """Connected providers, without credentials."""
        return self._c._request(Call("GET", "/console_setup/providers"))

    def verify(self, provider: str, *, app_id: Optional[str] = None, idempotency_key: Optional[str] = None) -> JSON:
        """Checks the stored credentials; ``app_id`` picks one app of a store connection."""
        return self._c._request(Call("POST", "/providers/verify", body=clean({"provider": provider, "app_id": app_id}), idempotency_key=idempotency_key))

    def set_forwarding(self, provider: str, *, url: Optional[str] = None, app_id: Optional[str] = None, idempotency_key: Optional[str] = None) -> JSON:
        """Passes every App Store or Google Play notification on to a second https URL, unchanged (e.g. RevenueCat while you switch).

        ``url=None`` turns it off.
        """
        body = clean({"provider": provider, "url": url, "app_id": app_id})
        return self._c._request(Call("POST", "/providers/forwarding", body=body, idempotency_key=idempotency_key))


class Imports(_Resource):
    """Moving customers and purchases from RevenueCat, Stripe, the stores or a CSV. Run with ``dry_run=True`` first."""

    def start(
        self,
        source: str,
        *,
        dry_run: bool = False,
        send_events: bool = False,
        csv: Optional[str] = None,
        ids: Optional[Sequence[str]] = None,
        options: Optional[JSON] = None,
        api_key: Optional[str] = None,
    ) -> JSON:
        """Queues an import job; poll :meth:`get`.

        ``source``: revenuecat_csv, revenuecat_api, stripe, app_store, play_store or csv. ``ids`` are original transaction ids
        (app_store) or purchase tokens (play_store). ``api_key`` is the RevenueCat secret key, sealed for the run only.
        Webhooks stay quiet unless ``send_events``.
        """
        body = clean(
            {
                "source": source,
                "dry_run": dry_run,
                "send_events": send_events,
                "csv": csv,
                "ids": list(ids) if ids is not None else None,
                "options": options,
                "api_key": api_key,
            }
        )
        return self._c._request(Call("POST", "/imports/start", body=body, unsafe=True))

    def get(self, import_id: str) -> JSON:
        """One job with its row report."""
        return self._c._request(Call("GET", "/imports/get", query={"import_id": import_id}))

    def list(self) -> List[JSON]:
        """Every import job, newest first."""
        return self._c._request(Call("GET", "/imports/list"))

    def cancel(self, import_id: str, *, idempotency_key: Optional[str] = None) -> JSON:
        """Stops a running job. Rows done so far stay."""
        return self._c._request(Call("POST", "/imports/cancel", body={"import_id": import_id}, idempotency_key=idempotency_key))


class Health(_Resource):
    def ready(self) -> JSON:
        """Database, Redis, worker and queue state. A "down" API raises an APIError with status 503."""
        return self._c._request(Call("GET", "/health/ready"))


__all__ = [
    "Customers",
    "Credits",
    "CheckoutSessions",
    "Subscriptions",
    "Refunds",
    "Orders",
    "Transactions",
    "Catalog",
    "Endpoints",
    "Events",
    "Analytics",
    "Referrals",
    "Legal",
    "Project",
    "Providers",
    "Imports",
    "Health",
    "Prices",
]
