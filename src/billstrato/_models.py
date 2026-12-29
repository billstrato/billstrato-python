"""Typed answers of the API.

Every model is a frozen dataclass built from the JSON answer. Fields the library
does not know yet are kept in ``raw``, so a newer API never breaks older code.
"""

from __future__ import annotations

import dataclasses
import datetime as _dt
import sys
import typing
from typing import Any, Dict, List, Optional, Type, TypeVar, Union

T = TypeVar("T")


def _parse_datetime(v: Any) -> Optional[_dt.datetime]:
    if v is None or v == "":
        return None
    if isinstance(v, _dt.datetime):
        return v
    s = str(v)
    if s.endswith("Z"):
        s = s[:-1] + "+00:00"
    # Python < 3.11 accepts at most 6 fraction digits.
    if "." in s:
        head, rest = s.split(".", 1)
        n = 0
        while n < len(rest) and rest[n].isdigit():
            n += 1
        frac, tz = rest[:n], rest[n:]
        s = f"{head}.{frac[:6].ljust(6, '0')}{tz}"
    return _dt.datetime.fromisoformat(s)


def _convert(tp: Any, v: Any) -> Any:
    if v is None:
        return None
    origin = typing.get_origin(tp)
    args = typing.get_args(tp)
    if origin is Union:
        inner = [a for a in args if a is not type(None)]
        return _convert(inner[0], v) if len(inner) == 1 else v
    if origin in (list, List):
        return [_convert(args[0], x) for x in v] if isinstance(v, list) else v
    if origin in (dict, Dict):
        return {k: _convert(args[1], x) for k, x in v.items()} if isinstance(v, dict) else v
    if tp is _dt.datetime:
        return _parse_datetime(v)
    if isinstance(tp, type) and dataclasses.is_dataclass(tp):
        return from_dict(tp, v) if isinstance(v, dict) else v
    if tp is int and isinstance(v, (int, float)) and not isinstance(v, bool):
        return int(v)
    return v


_HINTS: Dict[type, Dict[str, Any]] = {}


def from_dict(cls: Type[T], data: Dict[str, Any]) -> T:
    """Builds a model from an API answer. Unknown keys go to ``raw``."""
    hints = _HINTS.get(cls)
    if hints is None:
        hints = typing.get_type_hints(cls, vars(sys.modules[cls.__module__]))
        _HINTS[cls] = hints
    kwargs: Dict[str, Any] = {}
    for f in dataclasses.fields(cls):  # type: ignore[arg-type]
        if f.name == "raw":
            continue
        key = f.metadata.get("key", f.name)
        if key in data:
            kwargs[f.name] = _convert(hints[f.name], data[key])
    kwargs["raw"] = data
    return cls(**kwargs)


def _key(name: str) -> Any:
    return dataclasses.field(default=None, metadata={"key": name})


_RAW: Any = dataclasses.field(default_factory=dict, repr=False, compare=False)


@dataclasses.dataclass(frozen=True)
class CustomerRef:
    id: str = ""
    app_user_id: str = ""
    # Other ids of the same customer, merged after the sign-in or imported: an
    # account of yours may be named here only.
    aliases: List[str] = dataclasses.field(default_factory=list)
    raw: Dict[str, Any] = _RAW


@dataclasses.dataclass(frozen=True)
class Customer:
    id: str = ""
    app_user_id: str = ""
    email: Optional[str] = None
    display_name: Optional[str] = None
    country: Optional[str] = None
    locale: Optional[str] = None
    attributes: Optional[Dict[str, Any]] = None
    is_anonymous: bool = False
    referral_code: str = ""
    first_seen_at: Optional[_dt.datetime] = None
    last_seen_at: Optional[_dt.datetime] = None
    erased_at: Optional[_dt.datetime] = None
    # What the buyer entered at a checkout.
    billing_country: Optional[str] = None
    tax_id: Optional[str] = None
    raw: Dict[str, Any] = _RAW


@dataclasses.dataclass(frozen=True)
class Entitlement:
    identifier: str = ""
    active: bool = False
    source: str = ""
    expires_at: Optional[_dt.datetime] = None
    since: Optional[_dt.datetime] = None
    provider: Optional[str] = None
    will_renew: bool = False
    status: Optional[str] = None
    ownership: Optional[str] = None
    raw: Dict[str, Any] = _RAW

    @property
    def is_active(self) -> bool:
        if not self.active:
            return False
        return self.expires_at is None or self.expires_at > _dt.datetime.now(_dt.timezone.utc)


@dataclasses.dataclass(frozen=True)
class Subscription:
    id: str = ""
    provider: str = ""
    external_id: Optional[str] = None
    status: str = ""
    ownership: str = ""
    auto_renew: bool = False
    quantity: int = 0
    currency: str = ""
    amount_minor: int = 0
    product_id: Optional[str] = None
    price_id: Optional[str] = None
    product: Optional[str] = None
    product_name: Optional[str] = None
    external_product_id: str = ""
    started_at: Optional[_dt.datetime] = None
    current_period_start: Optional[_dt.datetime] = None
    current_period_end: Optional[_dt.datetime] = None
    trial_end: Optional[_dt.datetime] = None
    grace_until: Optional[_dt.datetime] = None
    resumes_at: Optional[_dt.datetime] = None
    canceled_at: Optional[_dt.datetime] = None
    ended_at: Optional[_dt.datetime] = None
    cancel_reason: str = ""
    management_url: Optional[str] = None
    # A plan change waiting for the end of the period.
    pending_price_id: Optional[str] = None
    pending_external_product_id: Optional[str] = None
    pending_change_at: Optional[_dt.datetime] = None
    # Set by a plan change the customer approves at the provider first (PayPal).
    approval_url: Optional[str] = None
    raw: Dict[str, Any] = _RAW

    @property
    def has_access(self) -> bool:
        return self.status in ("trialing", "active", "grace_period")


@dataclasses.dataclass(frozen=True)
class OrderItem:
    product_id: Optional[str] = None
    price_id: Optional[str] = None
    description: str = ""
    quantity: int = 0
    unit_amount_minor: int = 0
    raw: Dict[str, Any] = _RAW


@dataclasses.dataclass(frozen=True)
class Order:
    id: str = ""
    provider: str = ""
    external_id: Optional[str] = None
    status: str = ""
    ownership: str = ""
    currency: str = ""
    total_minor: int = 0
    tax_minor: int = 0
    discount_minor: int = 0
    refunded_minor: int = 0
    paid_at: Optional[_dt.datetime] = None
    created_at: Optional[_dt.datetime] = None
    items: List[OrderItem] = dataclasses.field(default_factory=list)
    raw: Dict[str, Any] = _RAW


@dataclasses.dataclass(frozen=True)
class Transaction:
    id: str = ""
    provider: str = ""
    external_id: str = ""
    kind: str = ""
    status: str = ""
    amount_minor: int = 0
    currency: str = ""
    payment_method: Optional[str] = None
    reason: Optional[str] = None
    occurred_at: Optional[_dt.datetime] = None
    subscription_id: Optional[str] = None
    order_id: Optional[str] = None
    # The provider's documents for the buyer; empty when it has none.
    receipt_url: Optional[str] = None
    invoice_url: Optional[str] = None
    invoice_pdf: Optional[str] = None
    raw: Dict[str, Any] = _RAW


@dataclasses.dataclass(frozen=True)
class CreditEntry:
    entitlement: str = ""
    delta: int = 0
    reason: str = ""
    note: str = ""
    created_at: Optional[_dt.datetime] = None
    expires_at: Optional[_dt.datetime] = None
    """When added credits lapse; ``expired_at`` when they did."""
    expired_at: Optional[_dt.datetime] = None
    grant_id: Optional[str] = None
    """The comp or credit grant that booked it (reason "grant")."""
    raw: Dict[str, Any] = _RAW


@dataclasses.dataclass(frozen=True)
class Grant:
    id: str = ""
    entitlement: str = ""
    source: str = ""
    """subscription, order, manual, referral or comp."""
    starts_at: Optional[_dt.datetime] = None
    expires_at: Optional[_dt.datetime] = None
    revoked_at: Optional[_dt.datetime] = None
    revoke_reason: str = ""
    note: str = ""
    status: str = ""
    """scheduled, active, expired or revoked."""
    editable: bool = False
    """True for manual and referral grants (update_grant, revoke_grant)."""
    comp_id: Optional[str] = None
    raw: Dict[str, Any] = _RAW


@dataclasses.dataclass(frozen=True)
class Comp:
    """A catalogue product given for free."""

    id: str = ""
    product: str = ""
    product_name: str = ""
    price_id: Optional[str] = None
    interval: str = ""
    interval_count: int = 0
    starts_at: Optional[_dt.datetime] = None
    expires_at: Optional[_dt.datetime] = None
    revoked_at: Optional[_dt.datetime] = None
    revoke_reason: str = ""
    note: str = ""
    status: str = ""
    """scheduled, active, expired or revoked."""
    next_refill_at: Optional[_dt.datetime] = None
    created_at: Optional[_dt.datetime] = None
    raw: Dict[str, Any] = _RAW


@dataclasses.dataclass(frozen=True)
class CreditGrant:
    """Credits booked once or every period."""

    id: str = ""
    entitlement: str = ""
    amount: int = 0
    interval: str = ""
    """once, day, week, month or year."""
    mode: str = ""
    """add or top_up."""
    starts_at: Optional[_dt.datetime] = None
    ends_at: Optional[_dt.datetime] = None
    expires_after: str = ""
    expires_at: Optional[_dt.datetime] = None
    revoked_at: Optional[_dt.datetime] = None
    revoke_reason: str = ""
    note: str = ""
    status: str = ""
    """scheduled, active, ended or revoked."""
    next_booking_at: Optional[_dt.datetime] = None
    periods_booked: int = 0
    created_at: Optional[_dt.datetime] = None
    raw: Dict[str, Any] = _RAW


@dataclasses.dataclass(frozen=True)
class ExpiringCredit:
    """Credits that lapse, with what is left of the booking."""

    entitlement: str = ""
    amount: int = 0
    expires_at: Optional[_dt.datetime] = None
    lot_id: str = ""
    raw: Dict[str, Any] = _RAW


@dataclasses.dataclass(frozen=True)
class CustomerGrants:
    """Everything a customer was given."""

    customer: CustomerRef = dataclasses.field(default_factory=CustomerRef)
    grants: List[Grant] = dataclasses.field(default_factory=list)
    comps: List[Comp] = dataclasses.field(default_factory=list)
    credit_grants: List[CreditGrant] = dataclasses.field(default_factory=list)
    expiring_credits: List[ExpiringCredit] = dataclasses.field(default_factory=list)
    raw: Dict[str, Any] = _RAW


@dataclasses.dataclass(frozen=True)
class RevokedResult:
    """Answer to revoking one grant, comp or credit grant. ``revoked`` is False when it already was."""

    id: str = ""
    entitlement: str = ""
    revoked: bool = False
    raw: Dict[str, Any] = _RAW


@dataclasses.dataclass(frozen=True)
class Receipt:
    """The provider's documents of one charge, for a "Download invoice" button."""

    id: str = ""
    provider: str = ""
    amount_minor: int = 0
    currency: str = ""
    status: str = ""
    occurred_at: Optional[_dt.datetime] = None
    # A link the provider does not have is empty.
    receipt_url: Optional[str] = None
    invoice_url: Optional[str] = None
    invoice_pdf: Optional[str] = None
    raw: Dict[str, Any] = _RAW


@dataclasses.dataclass(frozen=True)
class CustomerInfo:
    """Everything about one customer. Ask for entitlements, never for products or prices."""

    customer: Customer = dataclasses.field(default_factory=Customer)
    entitlements: Dict[str, Entitlement] = dataclasses.field(default_factory=dict)
    credits: Dict[str, int] = dataclasses.field(default_factory=dict)
    subscriptions: List[Subscription] = dataclasses.field(default_factory=list)
    orders: List[Order] = dataclasses.field(default_factory=list)
    transactions: List[Transaction] = dataclasses.field(default_factory=list)
    credit_ledger: List[CreditEntry] = dataclasses.field(default_factory=list)
    grants: List[Grant] = dataclasses.field(default_factory=list)
    comps: List[Comp] = dataclasses.field(default_factory=list)
    credit_grants: List[CreditGrant] = dataclasses.field(default_factory=list)
    expiring_credits: List[ExpiringCredit] = dataclasses.field(default_factory=list)
    generated_at: Optional[_dt.datetime] = None
    # Charges that have a receipt or an invoice.
    receipts: List[Receipt] = dataclasses.field(default_factory=list)
    raw: Dict[str, Any] = _RAW

    def has_entitlement(self, identifier: str) -> bool:
        e = self.entitlements.get(identifier)
        return e is not None and e.is_active

    def balance(self, identifier: str) -> int:
        return int(self.credits.get(identifier, 0))


@dataclasses.dataclass(frozen=True)
class Session:
    token: str = ""
    expires_at: Optional[_dt.datetime] = None
    customer: CustomerRef = dataclasses.field(default_factory=CustomerRef)
    raw: Dict[str, Any] = _RAW


@dataclasses.dataclass(frozen=True)
class GrantResult:
    id: str = ""
    entitlement: str = ""
    starts_at: Optional[_dt.datetime] = None
    expires_at: Optional[_dt.datetime] = None
    status: str = ""
    """scheduled or active."""
    raw: Dict[str, Any] = _RAW


@dataclasses.dataclass(frozen=True)
class CreditBalance:
    entitlement: str = ""
    balance: int = 0
    replayed: bool = False
    """True when the key was booked before: nothing changed."""
    raw: Dict[str, Any] = _RAW


@dataclasses.dataclass(frozen=True)
class ErasedSubscription:
    id: str = ""
    provider: str = ""
    raw: Dict[str, Any] = _RAW


@dataclasses.dataclass(frozen=True)
class EraseResult:
    erased: bool = False
    customer_id: str = ""
    # Subscriptions that no longer renew.
    renewals_stopped: List[ErasedSubscription] = dataclasses.field(default_factory=list)
    # Only the buyer can end these (App Store after a forced erasure). Tell them.
    still_renewing: List[ErasedSubscription] = dataclasses.field(default_factory=list)
    raw: Dict[str, Any] = _RAW


@dataclasses.dataclass(frozen=True)
class Checkout:
    id: str = ""
    url: str = ""
    provider: str = ""
    mode: str = ""
    currency: str = ""
    subtotal_minor: int = 0
    discount_minor: int = 0
    total_minor: int = 0
    expires_at: Optional[_dt.datetime] = None
    reused: bool = False
    # VAT in total_minor and "inclusive" or "exclusive"; missing on a reused checkout.
    tax_minor: int = 0
    tax_behavior: Optional[str] = None
    raw: Dict[str, Any] = _RAW


@dataclasses.dataclass(frozen=True)
class ManageLink:
    url: str = ""
    token: str = ""
    expires_at: Optional[_dt.datetime] = None
    direct_url: Optional[str] = None
    kind: Optional[str] = None
    # Personal one-click pages for this customer (BGB 312k cancellation, 356a withdrawal).
    cancel_url: Optional[str] = None
    withdraw_url: Optional[str] = None
    change_url: Optional[str] = None
    raw: Dict[str, Any] = _RAW


@dataclasses.dataclass(frozen=True)
class Refund:
    refunded_minor: int = 0
    currency: str = ""
    remaining_minor: int = 0
    raw: Dict[str, Any] = _RAW


@dataclasses.dataclass(frozen=True)
class Money:
    currency: str = ""
    amount_minor: int = 0
    raw: Dict[str, Any] = _RAW


@dataclasses.dataclass(frozen=True)
class CustomerListItem:
    id: str = _key("uuid")
    app_user_id: str = ""
    email: Optional[str] = None
    display_name: Optional[str] = None
    country: Optional[str] = None
    is_anonymous: bool = False
    first_seen_at: Optional[_dt.datetime] = None
    last_seen_at: Optional[_dt.datetime] = None
    erased_at: Optional[_dt.datetime] = None
    active_subscriptions: int = 0
    lifetime_value: List[Money] = dataclasses.field(default_factory=list)
    entitlements: List[str] = dataclasses.field(default_factory=list)
    credits: Dict[str, int] = dataclasses.field(default_factory=dict)
    raw: Dict[str, Any] = _RAW


@dataclasses.dataclass(frozen=True)
class SubscriptionListItem:
    id: str = _key("uuid")
    provider: str = ""
    external_subscription_id: str = ""
    status: str = ""
    ownership: str = ""
    auto_renew: bool = False
    quantity: int = 0
    currency: str = ""
    amount_minor: int = 0
    started_at: Optional[_dt.datetime] = None
    current_period_start: Optional[_dt.datetime] = None
    current_period_end: Optional[_dt.datetime] = None
    cancel_reason: str = ""
    customer_id: str = _key("customer_uuid")
    app_user_id: str = ""
    email: Optional[str] = None
    product_name: Optional[str] = None
    product_identifier: Optional[str] = None
    raw: Dict[str, Any] = _RAW


@dataclasses.dataclass(frozen=True)
class TransactionListItem:
    id: str = _key("uuid")
    provider: str = ""
    external_transaction_id: str = ""
    kind: str = ""
    status: str = ""
    amount_minor: int = 0
    currency: str = ""
    tax_minor: int = 0
    fee_minor: int = 0
    payment_method: Optional[str] = None
    country: Optional[str] = None
    occurred_at: Optional[_dt.datetime] = None
    customer_id: str = _key("customer_uuid")
    app_user_id: str = ""
    raw: Dict[str, Any] = _RAW


@dataclasses.dataclass(frozen=True)
class OrderListItem:
    id: str = _key("uuid")
    provider: str = ""
    external_order_id: str = ""
    status: str = ""
    currency: str = ""
    total_minor: int = 0
    refunded_minor: int = 0
    paid_at: Optional[_dt.datetime] = None
    created_at: Optional[_dt.datetime] = None
    customer_id: str = _key("customer_uuid")
    app_user_id: str = ""
    raw: Dict[str, Any] = _RAW


@dataclasses.dataclass(frozen=True)
class Price:
    id: str = ""
    currency: str = ""
    amount_minor: int = 0
    interval: Optional[str] = None
    interval_count: int = 1
    trial_days: int = 0
    raw: Dict[str, Any] = _RAW


@dataclasses.dataclass(frozen=True)
class ProductResult:
    id: str = ""
    identifier: str = ""
    prices: List[Price] = dataclasses.field(default_factory=list)
    requires_entitlement: str = ""
    """The entitlement a buyer must hold, empty if everybody may buy."""
    raw: Dict[str, Any] = _RAW


@dataclasses.dataclass(frozen=True)
class EndpointSecret:
    id: str = ""
    secret: Optional[str] = None
    """Shown once: store it to verify signatures."""
    previous_valid_until: Optional[_dt.datetime] = None
    raw: Dict[str, Any] = _RAW


@dataclasses.dataclass(frozen=True)
class TestDelivery:
    __test__ = False  # not a pytest class
    delivered: bool = False
    http_status: int = 0
    duration_ms: int = 0
    response: str = ""
    error: Optional[str] = None
    raw: Dict[str, Any] = _RAW


@dataclasses.dataclass(frozen=True)
class SimulationResult:
    scenario: str = ""
    customer: CustomerInfo = dataclasses.field(default_factory=CustomerInfo)
    raw: Dict[str, Any] = _RAW


@dataclasses.dataclass(frozen=True)
class ProjectContext:
    api_version: str = ""
    environment: str = ""
    key_preset: str = ""
    project: Dict[str, Any] = dataclasses.field(default_factory=dict)
    ai_clients_see_personal_data: bool = False
    #: The VAT that checkouts and receipts carry: behavior, rate_bps, reduced_rate_bps, automatic, note_de, note_en.
    tax: Dict[str, Any] = dataclasses.field(default_factory=dict)
    raw: Dict[str, Any] = _RAW


@dataclasses.dataclass(frozen=True)
class AttributionResult:
    attributed: bool = False
    reason: Optional[str] = None
    raw: Dict[str, Any] = _RAW


@dataclasses.dataclass(frozen=True)
class EventTransaction:
    id: str = ""
    provider: str = ""
    external_id: str = ""
    kind: str = ""
    status: str = ""
    amount_minor: int = 0
    currency: str = ""
    payment_method: Optional[str] = None
    subscription_id: Optional[str] = None
    order_id: Optional[str] = None
    occurred_at: Optional[_dt.datetime] = None
    # The provider's documents for the buyer; empty when it has none.
    receipt_url: Optional[str] = None
    invoice_url: Optional[str] = None
    invoice_pdf: Optional[str] = None
    raw: Dict[str, Any] = _RAW


@dataclasses.dataclass(frozen=True)
class EventData:
    """Fields events carry; which ones are set depends on the type (see the webhook docs)."""

    customer: Optional[CustomerRef] = None
    active: List[str] = dataclasses.field(default_factory=list)
    granted: List[str] = dataclasses.field(default_factory=list)
    revoked: List[str] = dataclasses.field(default_factory=list)
    subscription: Optional[Subscription] = None
    existing: Optional[Subscription] = None
    order: Optional[Order] = None
    transaction: Optional[EventTransaction] = None
    checkout: Optional[Dict[str, Any]] = None
    entitlement: Optional[str] = None
    delta: Optional[int] = None
    balance: Optional[int] = None
    reason: Optional[str] = None
    # credits.granted from a comp or credit grant (reason "grant"); credits.expired carries lot_id.
    grant_id: Optional[str] = None
    lot_id: Optional[str] = None
    expires_at: Optional[_dt.datetime] = None
    hint: Optional[str] = None
    # product.entitlements_changed carries {"id", "identifier"}, other events the identifier: see product_identifier.
    product: Any = None
    existing_owners: Optional[Dict[str, Any]] = None
    policy: Optional[str] = None
    effective: Optional[str] = None
    added: List[str] = dataclasses.field(default_factory=list)
    removed: List[str] = dataclasses.field(default_factory=list)
    # subscription.action_required / trial_ending
    invoice_id: Optional[str] = None
    hosted_invoice_url: Optional[str] = None
    amount_minor: Optional[int] = None
    currency: Optional[str] = None
    trial_end: Optional[_dt.datetime] = None
    # subscription.price_change_*
    migration_id: Optional[str] = None
    mode: Optional[str] = None
    effective_at: Optional[_dt.datetime] = None
    old_price: Optional[Dict[str, Any]] = None
    new_price: Optional[Dict[str, Any]] = None
    handled_by: Optional[str] = None
    consent_url: Optional[str] = None
    decided_by: Optional[str] = None
    # discount.redeemed
    discount: Optional[Dict[str, Any]] = None
    # refund.requested
    provider: Optional[str] = None
    transaction_id: Optional[str] = None
    product_id: Optional[str] = None
    answered: Optional[bool] = None
    delivery_status: Optional[str] = None
    consumption_percent: Optional[float] = None
    # legal.cancellation_received / legal.withdrawal_received
    legal_request: Optional[Dict[str, Any]] = None
    raw: Dict[str, Any] = _RAW

    @property
    def product_identifier(self) -> Optional[str]:
        """The product of the event, whether it came as an identifier or as an object."""
        if isinstance(self.product, dict):
            v = self.product.get("identifier")
            return v if isinstance(v, str) else None
        return self.product if isinstance(self.product, str) else None


@dataclasses.dataclass(frozen=True)
class Event:
    """One webhook delivery. Deliveries may repeat: remember ``id``. Order is not guaranteed."""

    id: str = ""
    type: str = ""
    api_version: str = ""
    environment: str = ""
    project_id: str = ""
    created_at: Optional[_dt.datetime] = None
    data: EventData = dataclasses.field(default_factory=EventData)
    raw: Dict[str, Any] = _RAW
