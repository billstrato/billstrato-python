# Changelog

## 0.1.7 (2027-01-01)

- `checkout.create(..., eligibility_checked=True)`: your server vouches that this customer may buy products with `requires_entitlement`, e.g. because it gave them the plan itself.

## 0.1.6 (2026-12-29)

- `ProjectContext.tax`: the VAT that checkouts and receipts carry (`behavior`, `rate_bps`, `reduced_rate_bps`, `automatic`, `note_de`, `note_en`).

## 0.1.5 (2026-12-29)

- Event type `subscription.price_change_reminder`: a week before an increase the customer has not answered. All price change events carry `customer`.

## 0.1.4 (2026-12-29)

- Maintenance release.

## 0.1.3 (2026-12-28)

- `ProjectContext.ai_clients_see_personal_data`: whether the workspace shows names, e-mail addresses and the like to its AI clients.

## 0.1.2 (2026-12-17)

- `"credit_policy": "reset_plan"` in `catalog.products.upsert`: a refill takes back only what is left of the plan's own credits; top-ups the customer bought stay. `"reset"` still clears the whole balance.
- `analytics.payment_methods()`, `analytics.top_products()` and `analytics.top_customers()`.
- Products for some customers only, e.g. credit top-ups for Pro: `catalog.products.upsert(..., requires_entitlement="pro")` (omitted keeps the rule, `""` removes it), `ProductResult.requires_entitlement` and the code `ENTITLEMENT_REQUIRED_TO_BUY` (409 at the checkout).

## 0.1.1 (2026-12-10)

- **Fixed:** `EraseResult.renewals_stopped` and `still_renewing` are lists of `ErasedSubscription` (`id`, `provider`), as the API answers; they were annotated as strings and held dicts.
- `receipt_url`, `invoice_url` and `invoice_pdf` on `Transaction` and `EventTransaction`; `CustomerInfo.receipts`; `Customer.billing_country` and `tax_id`; `Checkout.tax_minor` and `tax_behavior`.
- `DISCOUNT_VALUE_FIXED`: the API refuses an upsert that would change what a known promotion code is worth.

## 0.1.0 (2026-11-26)

First release.

- Sync client `Billstrato` and asyncio client `AsyncBillstrato` for every route a secret key may call
- Retries with backoff on 429, 5xx and network errors, honoring Retry-After; an idempotency key on every write
- Exceptions with the API error code, field errors and request id
- Webhook signature verification and typed events
- Typed answers (frozen dataclasses); unknown fields are kept in `raw`

Also in this release:
- Price migrations: move subscribers to another price with notice, `opt_in` consent for increases, and the customer's decision.
- Owner policy for product changes (`existing_owners`: apply_now, at_renewal, keep; `notify`; `remove_from_lifetime`) and the owner count of a product.
- Imports from RevenueCat (CSV and API), Stripe, App Store transaction ids, Google Play purchase tokens and CSV, with dry run and row report.
- Notification forwarding to a second URL, verifying one app of a store connection, sandbox reset, the revenue report and CSV/DATEV bookings export, the readiness check.
- Personal `cancel_url` / `withdraw_url` on manage links.
- Event types: subscription.action_required, subscription.trial_ending, subscription.price_change_*, product.entitlements_changed, customer.product_changed, refund.requested.
- Grant periods: `customers.grant(..., starts_at=, expires_at=)` (scheduled grants); `GrantResult` carries `starts_at` and `status`.
- `customers.grants()` lists grants, comps, credit grants and expiring credits; `customers.update_grant()` / `revoke_grant()` change or end one manual or referral grant.
- Comps (a product for free, credits refilled each period): `customers.create_comp()`, `update_comp()`, `revoke_comp()`.
- Credit grants (credits once or every day, week, month or year; `add` or `top_up`; optional lapse): `credits.create_grant()`, `update_grant()`, `revoke_grant()`.
- Credits that lapse: `credits.adjust(..., expires_at=)` and `credits.add(..., expires_at=)`; `CustomerInfo` gains `comps`, `credit_grants`, `expiring_credits`; ledger entries `expires_at`, `expired_at`, `grant_id`; grants `status`, `editable`, `comp_id`.
- Event type `credits.expired` (with `lot_id`); `credits.granted` from comps and credit grants carries `grant_id` and `expires_at`.
- Error codes `GRANT_NOT_EDITABLE`, `INVALID_PERIOD`, `INVALID_EXPIRY`.
- `subscriptions.change(..., effective="period_end")`: a plan change (downgrade) that waits for the end of the paid period; `Subscription.pending_price_id`, `pending_external_product_id`, `pending_change_at`, `approval_url` (PayPal).
- `catalog.discounts.upsert(..., max_per_customer=, first_purchase_only=)`; `ManageLink.change_url`.
- Event types `subscription.change_scheduled` and `subscription.change_canceled`.
- Price migrations report `skipped_reasons` (`change_scheduled`: the subscription has a scheduled plan change).
- `409 change_scheduled` from pause and extend while a plan change waits for the period end.
