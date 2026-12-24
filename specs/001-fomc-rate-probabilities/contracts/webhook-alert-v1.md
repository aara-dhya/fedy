# Contract: Rule-Based HMAC-Signed Webhook Alerts (`v1`)

**Feature**: `001-fomc-rate-probabilities` | **Event Type**: `market.sharp_move`

## Trigger Rule

Evaluated after each `MarketSnapshot` ingestion batch for every `upcoming` FOMC meeting and every outcome (`cut`, `hold`, `raise`):
1. Identify baseline snapshots for `(meeting_id, source)` within `[captured_at - lookback_hours, captured_at)`.
2. Compute `delta = current_p - baseline_p` against the earliest/reference snapshot in the lookback window (or max absolute excursion within the window, deterministic per snapshot ordering).
3. Trigger if `abs(delta) >= threshold_pp` (default `0.10`, i.e., 10 percentage points) AND no prior `alert_events` record exists for `(meeting_id, outcome)` with `detected_at >= now - cooldown_hours` (default `6h`).

## HTTP Request Format

- **Method**: `POST`
- **Target**: Runtime environment variable `FEDY_WEBHOOK_URL` (optional; if unset, alert is persisted with `delivery_status = "skipped_unconfigured"`).
- **Timeout & Retries**: 5s request timeout, up to 3 attempts on 5xx/network errors.

### Headers

| Header | Value | Description |
|--------|-------|-------------|
| `Content-Type` | `application/json; charset=utf-8` | Canonical UTF-8 JSON body |
| `X-Fedy-Event` | `market.sharp_move` | Event type discriminator |
| `X-Fedy-Timestamp` | `<unix_epoch_seconds>` | Integer UTC seconds used in signature |
| `X-Fedy-Alert-Id` | `<alert_id>` | Idempotency key for downstream consumers |
| `X-Fedy-Signature` | `sha256=<hex_digest>` | HMAC-SHA256 over `f"{timestamp}.{raw_body}"` using `FEDY_WEBHOOK_HMAC_SECRET` |

### JSON Payload Schema (Pydantic v2 `WebhookAlertPayload`)

```json
{
  "schema_version": "1.0",
  "event": "market.sharp_move",
  "alert_id": "alrt_01j...",
  "detected_at": "2026-12-21T13:45:00Z",
  "meeting": {
    "meeting_id": "fomc-2027-01-27",
    "meeting_date": "2027-01-27"
  },
  "move": {
    "outcome": "cut",
    "prior_probability": 0.28,
    "current_probability": 0.42,
    "delta": 0.14,
    "threshold_pp": 0.10,
    "lookback_hours": 24,
    "prior_captured_at": "2026-12-20T18:00:00Z",
    "current_captured_at": "2026-12-21T13:44:50Z",
    "source": "kalshi"
  },
  "disclaimer": "Informational probability alert from public data only. Not investment advice or trading signal."
}
```

## Signature Verification Algorithm (Recipient)

1. Verify `X-Fedy-Timestamp` is within acceptable clock skew (e.g., ±300 seconds).
2. Reconstruct `signed_payload = f"{timestamp}.{raw_body_utf8}"`.
3. Compute `expected = "sha256=" + hmac_sha256(secret, signed_payload).hexdigest()`.
4. Compare `X-Fedy-Signature` and `expected` using constant-time comparison (`hmac.compare_digest`).
