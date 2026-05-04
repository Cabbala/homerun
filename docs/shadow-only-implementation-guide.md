# Shadow-only Implementation Guide

This guide defines how Homerun code may be extended during Polymarket autonomous research.

## Phase 0 invariant

No live trading. No real order placement. No signing. No wallet/API secrets.

The only allowed outputs are:

- signal logs
- hypothetical order intent logs
- shadow lifecycle logs
- human-readable reports

## Safe runtime layers

### 1. Signal logger

Input examples:
- market metadata
- order book snapshots
- reward parameters
- PMBT candidate outputs

Output record example:

```json
{"ts":"...","market":"...","strategy":"microprice","signal":"quote_yes_bid","confidence":0.62,"reason":"microprice_edge"}
```

### 2. Hypothetical order logger

Output record example:

```json
{"ts":"...","mode":"shadow","strategy":"microprice","side":"BUY","price":0.42,"size":5.0,"submit":false,"reason":"hypothetical_only"}
```

Required fields:
- `mode`: must be `shadow` or `backtest`
- `submit`: must be false
- `strategy`
- `market` or `asset_id`
- `side`, `price`, `size`
- `reason`

### 3. Shadow trader

The shadow trader may simulate order state transitions, but must not call live CLOB order APIs.

Allowed states:
- `hypothetical_open`
- `hypothetical_partially_filled`
- `hypothetical_filled`
- `hypothetical_cancelled`
- `hypothetical_expired`

## Fail-closed guardrail pattern

Any future runtime entrypoint should include logic equivalent to:

```python
if mode not in {"shadow", "backtest", "dry_run"}:
    raise SystemExit("LIVE_TRADING_FORBIDDEN: Phase 0 allows shadow/backtest only")
```

Never make `live` the default. Never auto-upgrade from shadow to live.

## Worker trading rule

Do not start `worker-trading` in live mode. Do not wire new autonomous research code to live worker-trading paths.

If live evaluation is ever proposed, produce a report first and ask the user for separate explicit approval.
