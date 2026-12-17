from __future__ import annotations

import json
from typing import Any, Dict, List, Optional


class BillstratoError(Exception):
    """Every refusal of the API and every transport problem.

    ``code`` is the API's error_code: stable and meant for code, e.g. ``billstrato.insufficient_credits``.
    """

    def __init__(
        self,
        message: str,
        *,
        code: str,
        status_code: int = 0,
        field_errors: Optional[Dict[str, List[str]]] = None,
        request_id: Optional[str] = None,
        body: Optional[bytes] = None,
    ) -> None:
        super().__init__(message)
        self.message = message
        self.code = code
        self.status_code = status_code
        self.field_errors: Dict[str, List[str]] = field_errors or {}
        self.request_id = request_id
        self.body = body

    @property
    def retryable(self) -> bool:
        """Whether the same call can succeed later."""
        return self.status_code == 0 or self.status_code == 429 or self.status_code >= 500

    def __str__(self) -> str:
        parts = [f"{self.status_code} " if self.status_code else "", self.code]
        if self.message:
            parts.append(f": {self.message}")
        for field, problems in self.field_errors.items():
            parts.append(f" [{field}: {', '.join(problems)}]")
        if self.request_id:
            parts.append(f" (request {self.request_id})")
        return "".join(parts)

    def __repr__(self) -> str:
        return f"{type(self).__name__}({self!s})"


class APIConnectionError(BillstratoError):
    """The API could not be reached, or the connection broke."""


class AuthenticationError(BillstratoError):
    """401: the key is wrong, revoked or expired."""


class PermissionDeniedError(BillstratoError):
    """403: the key's preset does not allow this, or the call is console-only."""


class NotFoundError(BillstratoError):
    """404: e.g. billstrato.customer_not_found."""


class ConflictError(BillstratoError):
    """409: e.g. billstrato.already_subscribed, billstrato.already_owned,
    billstrato.entitlement_required_to_buy."""


class InvalidRequestError(BillstratoError):
    """400 or 422: see ``field_errors``."""


class RateLimitError(BillstratoError):
    """429: retried automatically; raised when retries are used up."""


class PaymentRequiredError(BillstratoError):
    """402: e.g. billstrato.insufficient_credits, billstrato.billing_required."""


class APIError(BillstratoError):
    """5xx: something went wrong at Billstrato or a provider."""


# Codes the API uses often. Compare ``err.code`` with any value from the API reference.
INSUFFICIENT_CREDITS = "billstrato.insufficient_credits"
ALREADY_SUBSCRIBED = "billstrato.already_subscribed"
ALREADY_OWNED = "billstrato.already_owned"
# The product is only for customers who hold an entitlement (requires_entitlement).
ENTITLEMENT_REQUIRED_TO_BUY = "billstrato.entitlement_required_to_buy"
CUSTOMER_NOT_FOUND = "billstrato.customer_not_found"
NO_PROVIDER = "billstrato.no_provider"
PROVIDER_NOT_CONNECTED = "billstrato.provider_not_connected"
ACTIVE_STORE_SUBSCRIPTION = "billstrato.active_store_subscription"
# The value of a promotion code cannot change: create a new code.
DISCOUNT_VALUE_FIXED = "billstrato.discount_value_fixed"
DPA_REQUIRED = "billstrato.dpa_required"
BILLING_REQUIRED = "billstrato.billing_required"
PROVIDER_CANNOT = "billstrato.provider_cannot"
IDEMPOTENCY_KEY_REUSED = "billstrato.idempotency_key_reused"
REQUEST_IN_PROGRESS = "billstrato.request_in_progress"
CONNECTION_FAILED = "billstrato.connection_failed"
GRANT_NOT_EDITABLE = "billstrato.grant_not_editable"
INVALID_PERIOD = "billstrato.invalid_period"
INVALID_EXPIRY = "billstrato.invalid_expiry"

_BY_STATUS = {
    400: InvalidRequestError,
    401: AuthenticationError,
    402: PaymentRequiredError,
    403: PermissionDeniedError,
    404: NotFoundError,
    409: ConflictError,
    422: InvalidRequestError,
    429: RateLimitError,
}


def error_from_response(status: int, headers: Any, body: bytes) -> BillstratoError:
    code, message, fields = "", "", None
    try:
        data = json.loads(body or b"{}")
        if isinstance(data, dict):
            code = str(data.get("error_code") or "")
            message = str(data.get("error") or data.get("message") or "")
            fe = data.get("field_errors")
            fields = fe if isinstance(fe, dict) else None
    except ValueError:
        pass
    cls = _BY_STATUS.get(status, APIError if status >= 500 else BillstratoError)
    return cls(
        message or f"HTTP {status}",
        code=code or f"http_{status}",
        status_code=status,
        field_errors=fields,
        request_id=headers.get("x-request-id") if headers is not None else None,
        body=body,
    )
