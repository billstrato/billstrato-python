"""Billstrato: one billing layer for Stripe, PayPal, Mollie, Klarna, the App Store and Google Play.

>>> from billstrato import Billstrato
>>> client = Billstrato("sk_test_…")
>>> client.customers.info("user_42").has_entitlement("pro")
"""

from typing import Any, Dict

from . import webhooks
from ._base import DEFAULT_BASE_URL, PRODUCTION, SANDBOX, VERSION
from ._client import AsyncBillstrato, Billstrato
from ._errors import (
    ACTIVE_STORE_SUBSCRIPTION,
    ALREADY_OWNED,
    ALREADY_SUBSCRIBED,
    BILLING_REQUIRED,
    CUSTOMER_NOT_FOUND,
    DPA_REQUIRED,
    IDEMPOTENCY_KEY_REUSED,
    INSUFFICIENT_CREDITS,
    NO_PROVIDER,
    PROVIDER_CANNOT,
    PROVIDER_NOT_CONNECTED,
    APIConnectionError,
    APIError,
    AuthenticationError,
    BillstratoError,
    ConflictError,
    InvalidRequestError,
    NotFoundError,
    PaymentRequiredError,
    PermissionDeniedError,
    RateLimitError,
)
from ._models import (
    Checkout,
    CreditBalance,
    Customer,
    CustomerInfo,
    CustomerListItem,
    Entitlement,
    Event,
    EventData,
    ManageLink,
    Order,
    Session,
    Subscription,
    Transaction,
)
from .webhooks import SignatureVerificationError, construct_event, verify_signature

__version__ = VERSION


def export_bytes(export: Dict[str, Any]) -> bytes:
    """The file of :meth:`Analytics.export_bookings` exactly as it belongs on disk (DATEV files are Latin-1)."""
    content = str(export.get("content", ""))
    if export.get("encoding") == "latin1-bytes":
        return content.encode("latin-1")
    return content.encode("utf-8")


__all__ = [
    "Billstrato",
    "AsyncBillstrato",
    "webhooks",
    "construct_event",
    "verify_signature",
    "SignatureVerificationError",
    "BillstratoError",
    "APIConnectionError",
    "APIError",
    "AuthenticationError",
    "ConflictError",
    "InvalidRequestError",
    "NotFoundError",
    "PaymentRequiredError",
    "PermissionDeniedError",
    "RateLimitError",
    "INSUFFICIENT_CREDITS",
    "ALREADY_SUBSCRIBED",
    "ALREADY_OWNED",
    "CUSTOMER_NOT_FOUND",
    "NO_PROVIDER",
    "PROVIDER_NOT_CONNECTED",
    "ACTIVE_STORE_SUBSCRIPTION",
    "DPA_REQUIRED",
    "BILLING_REQUIRED",
    "PROVIDER_CANNOT",
    "export_bytes",
    "IDEMPOTENCY_KEY_REUSED",
    "Checkout",
    "CreditBalance",
    "Customer",
    "CustomerInfo",
    "CustomerListItem",
    "Entitlement",
    "Event",
    "EventData",
    "ManageLink",
    "Order",
    "Session",
    "Subscription",
    "Transaction",
    "SANDBOX",
    "PRODUCTION",
    "DEFAULT_BASE_URL",
    "__version__",
]
