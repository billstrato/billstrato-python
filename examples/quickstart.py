"""Is the customer allowed to use Pro, and book five credits.

BILLSTRATO_SECRET_KEY=sk_test_… python examples/quickstart.py user_42
"""

import sys
import time

from billstrato import INSUFFICIENT_CREDITS, Billstrato, NotFoundError, PaymentRequiredError

user = sys.argv[1] if len(sys.argv) > 1 else "user_42"

with Billstrato() as client:
    try:
        info = client.customers.info(user)
    except NotFoundError:
        sys.exit(f"{user} is not known yet")
    print("pro:", info.has_entitlement("pro"), "coins:", info.balance("coins"))

    try:
        balance = client.credits.consume(user, "coins", 5, key=f"example-{time.time_ns()}", note="example")
        print("coins left:", balance.balance)
    except PaymentRequiredError as e:
        if e.code != INSUFFICIENT_CREDITS:
            raise
        print("not enough coins")
