from __future__ import annotations

import json
from typing import Any, Dict, List, Optional, Tuple

import httpx
import pytest

from billstrato import AsyncBillstrato, Billstrato


class Recorder:
    """Answers with a queue of (status, body, headers) and records every request."""

    def __init__(self, answers: Optional[List[Tuple[int, Any, Dict[str, str]]]] = None) -> None:
        self.answers = list(answers or [])
        self.requests: List[httpx.Request] = []

    def __call__(self, request: httpx.Request) -> httpx.Response:
        self.requests.append(request)
        status, body, headers = self.answers.pop(0) if self.answers else (200, {"result": {}}, {})
        content = body if isinstance(body, (bytes, str)) else json.dumps(body)
        return httpx.Response(status, content=content, headers={"content-type": "application/json", **headers})

    def body(self, i: int = -1) -> Dict[str, Any]:
        raw = self.requests[i].content
        return json.loads(raw) if raw else {}


@pytest.fixture
def make_client():
    def make(*answers: Tuple[int, Any, Dict[str, str]]) -> Tuple[Billstrato, Recorder]:
        rec = Recorder(list(answers))
        c = Billstrato("sk_test_abc", base_url="https://api.test/api/v1", http_client=httpx.Client(transport=httpx.MockTransport(rec)))
        c._sleep = lambda s: None
        return c, rec

    return make


@pytest.fixture
def make_async_client():
    def make(*answers: Tuple[int, Any, Dict[str, str]]) -> Tuple[AsyncBillstrato, Recorder]:
        rec = Recorder(list(answers))
        c = AsyncBillstrato("sk_test_abc", base_url="https://api.test/api/v1", http_client=httpx.AsyncClient(transport=httpx.MockTransport(rec)))

        async def no_sleep(s: float) -> None:
            return None

        c._sleep = no_sleep
        return c, rec

    return make
