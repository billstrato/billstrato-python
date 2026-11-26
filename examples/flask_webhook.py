"""A Flask webhook receiver that keeps access in step with Billstrato.

pip install flask billstrato
BILLSTRATO_WEBHOOK_SECRET=whsec_… flask --app examples/flask_webhook run
"""

import os

from flask import Flask, request

from billstrato import webhooks

app = Flask(__name__)
SECRET = os.environ["BILLSTRATO_WEBHOOK_SECRET"]
seen: set = set()  # event ids: deliveries may repeat (use your database)
access: dict = {}  # app user id -> entitlements


@app.post("/billstrato/webhook")
def billstrato_webhook():
    try:
        event = webhooks.construct_event(request.get_data(), request.headers.get(webhooks.SIGNATURE_HEADER), SECRET)
    except webhooks.SignatureVerificationError:
        return "bad signature", 400
    if event.id in seen:
        return "", 200
    seen.add(event.id)
    if event.type == "customer.entitlements_changed":
        access[event.data.customer.app_user_id] = event.data.active
    elif event.type == "subscription.duplicate":
        app.logger.warning("%s pays twice: %s", event.data.customer.app_user_id, event.data.hint)
    return "", 200
