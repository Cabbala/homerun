# Scanner SLO Open-Incident Diagnostics

`scripts/monitoring/scanner_slo_open_incidents_report.py` creates a read-only
diagnostic artifact for `scanner_slo` health snapshots. It preserves breached
SLO counts and adds per-incident rows when the local `scanner_slo_incidents`
table is reachable.

The report is shadow/backtest diagnostics only. It does not start
`worker-trading`, read trading credentials, sign orders, submit orders, cancel
orders, or tune SLO thresholds. Output JSON and Markdown include:

- `orders_submitted=false`
- `orders_signed=false`
- `orders_cancelled=false`
- `credentials_required=false`
- `live_trading_worker_started=false`
- `worker_trading_started=false`

Example:

```bash
uv run --project backend python scripts/monitoring/scanner_slo_open_incidents_report.py \
  --health-json /opt/polymarket-lab/data/health/homerun_health_20260607T123053Z.json
```

If incident rows cannot be read, the artifact is marked
`diagnostic_status=aggregate_only` rather than hiding the SLO breach.
