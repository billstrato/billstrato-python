"""FastAPI: an entitlement check, a checkout and a webhook receiver with the asyncio client.

pip install fastapi uvicorn billstrato
BILLSTRATO_SECRET_KEY=sk_test_… BILLSTRATO_WEBHOOK_SECRET=whsec_… uvicorn examples.fastapi_app:app
"""

import os
from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException, Request

from billstrato import ALREADY_SUBSCRIBED, AsyncBillstrato, ConflictError, webhooks

SECRET = os.environ.get("BILLSTRATO_WEBHOOK_SECRET", "")
client: AsyncBillstrato


@asynccontextmanager
async def lifespan(app: FastAPI):
    global client
    async with AsyncBillstrato() as c:
        client = c
        yield


app = FastAPI(lifespan=lifespan)


@app.get("/me/{user_id}/pro")
async def has_pro(user_id: str):
    return {"pro": await client.customers.has_entitlement(user_id, "pro")}


@app.post("/me/{user_id}/checkout")
async def checkout(user_id: str, price_id: str):
    try:
        co = await client.checkout.create(
            user_id,
            [{"price_uuid": price_id}],
            success_url="https://example.com/thanks",
            cancel_url="https://example.com/pricing",
        )
    except ConflictError as e:
        if e.code == ALREADY_SUBSCRIBED:
            raise HTTPException(409, "You already have this plan.") from e
        raise
    return {"url": co.url}


@app.post("/billstrato/webhook")
async def billstrato_webhook(request: Request):
    body = await request.body()
    try:
        event = webhooks.construct_event(body, request.headers.get("billstrato-signature"), SECRET)
    except webhooks.SignatureVerificationError as e:
        raise HTTPException(400, "bad signature") from e
    if event.type == "customer.entitlements_changed":
        ...  # store event.data.active for event.data.customer.app_user_id
    return {"ok": True}
