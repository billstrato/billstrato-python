from __future__ import annotations

import email.utils
import json
import os
import platform
import random
import secrets
import time
from dataclasses import dataclass, field
from typing import Any, Dict, Mapping, Optional, Tuple

import httpx

from ._errors import REQUEST_IN_PROGRESS, APIConnectionError, BillstratoError, error_from_response

VERSION = "0.1.0"
DEFAULT_BASE_URL = "https://api.billstrato.com/api/v1"
SANDBOX = "sandbox"
PRODUCTION = "production"


@dataclass
class Call:
    """One API route, as the resources describe it."""

    method: str
    path: str
    query: Optional[Dict[str, Any]] = None
    body: Optional[Dict[str, Any]] = None
    # Writes the API cannot deduplicate: retried only after a 429.
    unsafe: bool = False
    idempotency_key: Optional[str] = None
    headers: Dict[str, str] = field(default_factory=dict)


def clean(d: Mapping[str, Any]) -> Dict[str, Any]:
    """Drops None values, so optional arguments are left out of the request."""
    return {k: v for k, v in d.items() if v is not None}


class _Settings:
    def __init__(
        self,
        api_key: Optional[str],
        base_url: Optional[str],
        timeout: float,
        max_retries: int,
        app_info: Optional[str],
    ) -> None:
        key = (api_key if api_key is not None else os.environ.get("BILLSTRATO_SECRET_KEY", "")).strip()
        if not key:
            raise ValueError("billstrato: pass api_key or set BILLSTRATO_SECRET_KEY")
        if key.startswith("pk_"):
            raise ValueError("billstrato: this is a publishable key (pk_); the server library needs a secret key (sk_test_ or sk_live_)")
        self.api_key = key
        self.base_url = (base_url or os.environ.get("BILLSTRATO_BASE_URL") or DEFAULT_BASE_URL).rstrip("/")
        self.timeout = timeout
        self.max_retries = max(0, max_retries)
        ua = f"billstrato-python/{VERSION} (Python {platform.python_version()}; httpx {httpx.__version__})"
        self.user_agent = ua + (f" {app_info}" if app_info else "")

    @property
    def environment(self) -> str:
        return SANDBOX if self.api_key.startswith("sk_test_") else PRODUCTION

    def build(self, call: Call) -> Tuple[str, str, Dict[str, str], Optional[Dict[str, Any]], Optional[bytes]]:
        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Accept": "application/json",
            "User-Agent": self.user_agent,
        }
        payload = None
        if call.body is not None:
            payload = json.dumps(call.body, default=_json_default, separators=(",", ":")).encode()
            headers["Content-Type"] = "application/json"
        if call.method != "GET":
            if not call.idempotency_key:
                call.idempotency_key = "sdk-py-" + secrets.token_hex(16)
            headers["Idempotency-Key"] = call.idempotency_key
        headers.update(call.headers)
        query = {k: _query_value(v) for k, v in (call.query or {}).items() if v is not None}
        return call.method, self.base_url + call.path, headers, query or None, payload

    def retry_after(self, call: Call, attempt: int, response: Optional[httpx.Response], error: Optional[Exception]) -> Optional[float]:
        """Seconds to wait before the next attempt, or None to stop."""
        if attempt >= self.max_retries:
            return None
        if error is not None:
            return None if call.unsafe else _backoff(attempt)
        assert response is not None
        status = response.status_code
        if status == 409:
            try:
                if response.json().get("error_code") == REQUEST_IN_PROGRESS:
                    return _backoff(attempt)
            except ValueError:
                pass
            return None
        if status == 429:
            return _retry_after_header(response) or _backoff(attempt)
        if status in (500, 502, 503, 504) and not call.unsafe:
            return _retry_after_header(response) or _backoff(attempt)
        return None

    @staticmethod
    def decode(response: httpx.Response) -> Any:
        if response.status_code >= 300:
            raise error_from_response(response.status_code, response.headers, response.content)
        if not response.content:
            return None
        try:
            data = response.json()
        except ValueError as e:
            raise BillstratoError(
                f"the answer could not be read: {e}",
                code="billstrato.unreadable_answer",
                status_code=response.status_code,
                request_id=response.headers.get("x-request-id"),
                body=response.content,
            ) from e
        # Engine routes answer {"result": …}; list routes answer bare.
        if isinstance(data, dict) and len(data) == 1 and "result" in data:
            return data["result"]
        return data


def connection_error(e: Exception) -> APIConnectionError:
    return APIConnectionError(str(e) or type(e).__name__, code="billstrato.connection_failed")


def _backoff(attempt: int) -> float:
    d = min(0.5 * (2**attempt), 8.0)
    return d / 2 + random.uniform(0, d / 2)


def _retry_after_header(response: httpx.Response) -> Optional[float]:
    v = response.headers.get("retry-after")
    if not v:
        return None
    try:
        return min(max(float(v), 0.0), 60.0)
    except ValueError:
        pass
    try:
        when = email.utils.parsedate_to_datetime(v)
        return min(max(when.timestamp() - time.time(), 0.0), 60.0)
    except (TypeError, ValueError):
        return None


def _json_default(v: Any) -> Any:
    if hasattr(v, "isoformat"):
        return v.isoformat()
    raise TypeError(f"cannot send {type(v).__name__} as JSON")


def _query_value(v: Any) -> str:
    if isinstance(v, bool):
        return "true" if v else "false"
    return str(v)
