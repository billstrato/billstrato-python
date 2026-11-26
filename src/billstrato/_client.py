from __future__ import annotations

import asyncio
import time
from typing import Any, List, Optional, Type, TypeVar, Union, overload

import httpx

from . import _async_resources as ar
from . import _resources as r
from ._base import Call, _Settings, connection_error
from ._models import from_dict

T = TypeVar("T")


class Billstrato:
    """The Billstrato API for your server.

    >>> client = Billstrato("sk_test_…")            # or set BILLSTRATO_SECRET_KEY
    >>> client.customers.info("user_42").has_entitlement("pro")

    Calls retry safely on rate limits and network errors and send an idempotency key with every write.
    Refusals raise a ``BillstratoError`` subclass carrying the API's ``code``.
    """

    def __init__(
        self,
        api_key: Optional[str] = None,
        *,
        base_url: Optional[str] = None,
        timeout: float = 30.0,
        max_retries: int = 2,
        app_info: Optional[str] = None,
        http_client: Optional[httpx.Client] = None,
    ) -> None:
        self._s = _Settings(api_key, base_url, timeout, max_retries, app_info)
        self._http = http_client or httpx.Client(timeout=timeout)
        self._own_http = http_client is None
        self._sleep = time.sleep
        self.customers = r.Customers(self)
        self.credits = r.Credits(self)
        self.checkout = r.CheckoutSessions(self)
        self.subscriptions = r.Subscriptions(self)
        self.refunds = r.Refunds(self)
        self.orders = r.Orders(self)
        self.transactions = r.Transactions(self)
        self.catalog = r.Catalog(self)
        self.endpoints = r.Endpoints(self)
        self.events = r.Events(self)
        self.analytics = r.Analytics(self)
        self.referrals = r.Referrals(self)
        self.legal = r.Legal(self)
        self.project = r.Project(self)
        self.providers = r.Providers(self)
        self.imports = r.Imports(self)
        self.health = r.Health(self)

    @property
    def environment(self) -> str:
        """ "sandbox" for sk_test_ keys, else "production"."""
        return self._s.environment

    @overload
    def _request(self, call: Call) -> Any: ...
    @overload
    def _request(self, call: Call, model: Type[T]) -> T: ...

    def _request(self, call: Call, model: Optional[Type[Any]] = None) -> Any:
        method, url, headers, query, payload = self._s.build(call)
        attempt = 0
        while True:
            response: Optional[httpx.Response] = None
            error: Optional[Exception] = None
            try:
                response = self._http.request(method, url, headers=headers, params=query, content=payload, timeout=self._s.timeout)
            except httpx.TransportError as e:
                error = e
            wait = self._s.retry_after(call, attempt, response, error)
            if wait is not None:
                self._sleep(wait)
                attempt += 1
                continue
            if error is not None:
                raise connection_error(error) from error
            assert response is not None
            data = self._s.decode(response)
            return from_dict(model, data) if model is not None and isinstance(data, dict) else data

    def _request_list(self, call: Call, model: Type[T]) -> List[T]:
        data = self._request(call)
        return [from_dict(model, x) for x in (data or [])]

    def close(self) -> None:
        if self._own_http:
            self._http.close()

    def __enter__(self) -> Billstrato:
        return self

    def __exit__(self, *exc: Any) -> None:
        self.close()


class AsyncBillstrato:
    """The Billstrato API for asyncio servers (FastAPI, aiohttp, …). Same methods as ``Billstrato``, awaited.

    >>> async with AsyncBillstrato() as client:
    ...     info = await client.customers.info("user_42")
    """

    def __init__(
        self,
        api_key: Optional[str] = None,
        *,
        base_url: Optional[str] = None,
        timeout: float = 30.0,
        max_retries: int = 2,
        app_info: Optional[str] = None,
        http_client: Optional[httpx.AsyncClient] = None,
    ) -> None:
        self._s = _Settings(api_key, base_url, timeout, max_retries, app_info)
        self._http = http_client or httpx.AsyncClient(timeout=timeout)
        self._own_http = http_client is None
        self._sleep = asyncio.sleep
        self.customers = ar.AsyncCustomers(self)
        self.credits = ar.AsyncCredits(self)
        self.checkout = ar.AsyncCheckoutSessions(self)
        self.subscriptions = ar.AsyncSubscriptions(self)
        self.refunds = ar.AsyncRefunds(self)
        self.orders = ar.AsyncOrders(self)
        self.transactions = ar.AsyncTransactions(self)
        self.catalog = ar.AsyncCatalog(self)
        self.endpoints = ar.AsyncEndpoints(self)
        self.events = ar.AsyncEvents(self)
        self.analytics = ar.AsyncAnalytics(self)
        self.referrals = ar.AsyncReferrals(self)
        self.legal = ar.AsyncLegal(self)
        self.project = ar.AsyncProject(self)
        self.providers = ar.AsyncProviders(self)
        self.imports = ar.AsyncImports(self)
        self.health = ar.AsyncHealth(self)

    @property
    def environment(self) -> str:
        return self._s.environment

    @overload
    async def _request(self, call: Call) -> Any: ...
    @overload
    async def _request(self, call: Call, model: Type[T]) -> T: ...

    async def _request(self, call: Call, model: Optional[Type[Any]] = None) -> Any:
        method, url, headers, query, payload = self._s.build(call)
        attempt = 0
        while True:
            response: Optional[httpx.Response] = None
            error: Optional[Exception] = None
            try:
                response = await self._http.request(method, url, headers=headers, params=query, content=payload, timeout=self._s.timeout)
            except httpx.TransportError as e:
                error = e
            wait = self._s.retry_after(call, attempt, response, error)
            if wait is not None:
                await self._sleep(wait)
                attempt += 1
                continue
            if error is not None:
                raise connection_error(error) from error
            assert response is not None
            data = self._s.decode(response)
            return from_dict(model, data) if model is not None and isinstance(data, dict) else data

    async def _request_list(self, call: Call, model: Type[T]) -> List[T]:
        data = await self._request(call)
        return [from_dict(model, x) for x in (data or [])]

    async def aclose(self) -> None:
        if self._own_http:
            await self._http.aclose()

    async def __aenter__(self) -> AsyncBillstrato:
        return self

    async def __aexit__(self, *exc: Any) -> None:
        await self.aclose()


Client = Union[Billstrato, AsyncBillstrato]
