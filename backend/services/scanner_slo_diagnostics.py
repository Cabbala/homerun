"""Read-only Scanner SLO incident diagnostics.

The helpers in this module shape existing health snapshots and persisted
SLO incidents into operator-facing rows. They do not mutate scanner state,
start workers, read trading credentials, or submit orders.
"""

from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path
from typing import Any


SAFETY_FALSE_FIELDS: tuple[str, ...] = (
    "orders_submitted",
    "orders_signed",
    "orders_cancelled",
    "credentials_required",
    "live_trading_worker_started",
    "worker_trading_started",
)

_AGE_METRICS = {
    "last_fast_scan_age_seconds": {
        "failure_mode": "fast_scan_stale",
        "direction": "above_maximum",
        "action_hint": "Inspect scanner fast-scan lane progress, queue pressure, and recent scanner errors.",
    },
    "full_coverage_completion_time": {
        "failure_mode": "full_coverage_cycle_slow",
        "direction": "above_maximum",
        "action_hint": "Inspect full-coverage lane duration, market-universe refresh pressure, and heavy-lane watchdogs.",
    },
    "opportunity_price_age_p95": {
        "failure_mode": "opportunity_prices_stale",
        "direction": "above_maximum",
        "action_hint": "Inspect scanner opportunity refresh cadence and price-history freshness before tuning thresholds.",
    },
    "opportunity_last_detected_age_p95": {
        "failure_mode": "opportunity_detection_stale",
        "direction": "above_maximum",
        "action_hint": "Inspect opportunity-state last_seen freshness and scanner run cadence.",
    },
}

_LOWER_IS_BREACH_METRICS = {
    "coverage_ratio": {
        "failure_mode": "coverage_below_target",
        "direction": "below_minimum",
        "action_hint": "Inspect full-snapshot coverage ratio and whether a heavy cycle was still in progress.",
    },
}

_DEFAULT_THRESHOLDS = {
    "last_fast_scan_age_seconds": 120.0,
    "full_coverage_completion_time": 900.0,
    "opportunity_price_age_p95": 60.0,
    "opportunity_last_detected_age_p95": 180.0,
    "coverage_ratio": 0.95,
}


def safety_false_payload() -> dict[str, bool]:
    return {field: False for field in SAFETY_FALSE_FIELDS}


def utc_now_z() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def read_json_file(path: str | Path) -> dict[str, Any]:
    import json

    with Path(path).open("r", encoding="utf-8") as handle:
        payload = json.load(handle)
    return payload if isinstance(payload, dict) else {}


def write_json_file(path: str | Path, payload: dict[str, Any]) -> None:
    import json

    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(payload, indent=2, sort_keys=True, ensure_ascii=True) + "\n", encoding="utf-8")


def _as_dict(value: Any) -> dict[str, Any]:
    return dict(value) if isinstance(value, dict) else {}


def _as_float(value: Any) -> float | None:
    if value is None:
        return None
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def _round_float(value: float | None, digits: int = 3) -> float | None:
    if value is None:
        return None
    return round(float(value), digits)


def _parse_utc(value: Any) -> datetime | None:
    if not isinstance(value, str) or not value.strip():
        return None
    text = value.strip()
    if text.endswith("Z"):
        text = text[:-1] + "+00:00"
    try:
        parsed = datetime.fromisoformat(text)
    except ValueError:
        return None
    if parsed.tzinfo is None:
        return parsed.replace(tzinfo=timezone.utc)
    return parsed.astimezone(timezone.utc)


def _age_seconds_since(value: Any, generated_at_utc: str) -> float | None:
    started_at = _parse_utc(value)
    generated_at = _parse_utc(generated_at_utc)
    if started_at is None or generated_at is None:
        return None
    return max(0.0, (generated_at - started_at).total_seconds())


def _metric_metadata(metric: str) -> dict[str, str]:
    metric_key = str(metric or "").strip().lower()
    if metric_key in _LOWER_IS_BREACH_METRICS:
        return dict(_LOWER_IS_BREACH_METRICS[metric_key])
    if metric_key in _AGE_METRICS:
        return dict(_AGE_METRICS[metric_key])
    return {
        "failure_mode": "unknown_scanner_slo_metric",
        "direction": "above_maximum",
        "action_hint": "Inspect the persisted incident details for this scanner SLO metric.",
    }


def extract_worker_status(health_snapshot: dict[str, Any], worker_name: str) -> dict[str, Any]:
    """Extract a worker snapshot from known health snapshot shapes."""

    target = str(worker_name or "").strip()
    if not target:
        return {}

    roots: list[dict[str, Any]] = []
    if isinstance(health_snapshot, dict):
        roots.append(health_snapshot)
        endpoints = _as_dict(health_snapshot.get("endpoints"))
        detailed = _as_dict(endpoints.get("detailed"))
        detailed_data = _as_dict(detailed.get("data"))
        if detailed_data:
            roots.append(detailed_data)
        data = _as_dict(health_snapshot.get("data"))
        if data:
            roots.append(data)

    for root in roots:
        services = _as_dict(root.get("services"))
        candidates = (
            root.get("workers"),
            services.get("workers"),
        )
        for workers in candidates:
            if isinstance(workers, dict):
                worker = workers.get(target)
                if isinstance(worker, dict):
                    return dict(worker)
            if isinstance(workers, list):
                for worker in workers:
                    if isinstance(worker, dict) and str(worker.get("worker_name") or "") == target:
                        return dict(worker)
    return {}


def extract_service_status(health_snapshot: dict[str, Any], service_name: str) -> dict[str, Any]:
    target = str(service_name or "").strip()
    if not target:
        return {}
    endpoints = _as_dict(health_snapshot.get("endpoints"))
    detailed = _as_dict(endpoints.get("detailed"))
    detailed_data = _as_dict(detailed.get("data"))
    roots = [health_snapshot, detailed_data, _as_dict(health_snapshot.get("data"))]
    for root in roots:
        services = _as_dict(root.get("services"))
        service = services.get(target)
        if isinstance(service, dict):
            return dict(service)
    return {}


def extract_endpoint_data(health_snapshot: dict[str, Any], endpoint_name: str) -> dict[str, Any]:
    endpoint = _as_dict(_as_dict(health_snapshot.get("endpoints")).get(endpoint_name))
    return _as_dict(endpoint.get("data"))


def worker_trading_detected_from_health(health_snapshot: dict[str, Any]) -> bool:
    docker_ps = _as_dict(health_snapshot.get("docker_ps"))
    output = str(docker_ps.get("output") or "")
    for line in output.splitlines():
        normalized = line.strip().lower().replace("_", "-")
        if "worker-trading" in normalized:
            return True
    return False


def build_incident_row(
    incident: dict[str, Any],
    *,
    scanner_worker: dict[str, Any] | None = None,
    scanner_slo_worker: dict[str, Any] | None = None,
    generated_at_utc: str,
) -> dict[str, Any]:
    metric = str(incident.get("metric") or "").strip().lower()
    details = _as_dict(incident.get("details"))
    metadata = _metric_metadata(metric)
    direction = metadata["direction"]

    observed = _as_float(incident.get("observed_value"))
    if observed is None:
        observed = _as_float(details.get("value"))
    threshold = _as_float(incident.get("threshold_value"))
    if threshold is None:
        threshold = _as_float(details.get("threshold"))

    if observed is not None and threshold is not None:
        if direction == "below_minimum":
            breach_by = threshold - observed
        else:
            breach_by = observed - threshold
        threshold_distance_pct = abs(breach_by) / abs(threshold) if threshold else None
    else:
        breach_by = None
        threshold_distance_pct = None

    scanner_stats = _as_dict((_as_dict(scanner_worker or {})).get("stats"))
    scanner_slo_stats = _as_dict((_as_dict(scanner_slo_worker or {})).get("stats"))
    opened_at = incident.get("opened_at")

    return {
        "metric": metric,
        "severity": str(incident.get("severity") or "warning"),
        "status": str(incident.get("status") or "open"),
        "failure_mode": metadata["failure_mode"],
        "breach_direction": direction,
        "observed_value": _round_float(observed),
        "threshold_value": _round_float(threshold),
        "breach_by": _round_float(breach_by),
        "threshold_distance_pct": _round_float(threshold_distance_pct, 4),
        "observed_value_kind": str(
            incident.get("observed_value_kind")
            or details.get("observed_value_kind")
            or "persisted_exact"
        ),
        "evidence_source": str(
            incident.get("evidence_source")
            or details.get("evidence_source")
            or "scanner_slo_incidents"
        ),
        "health_inferred": bool(incident.get("health_inferred") or details.get("health_inferred", False)),
        "opened_at": opened_at,
        "last_seen_at": incident.get("last_seen_at"),
        "open_duration_seconds": _round_float(_age_seconds_since(opened_at, generated_at_utc), 3),
        "scanner_running": bool(details.get("scanner_running", scanner_worker.get("running") if scanner_worker else False)),
        "scanner_enabled": bool(details.get("scanner_enabled", scanner_worker.get("enabled") if scanner_worker else False)),
        "coverage_cycle_in_progress": bool(details.get("coverage_cycle_in_progress", False)),
        "scanner_activity": scanner_worker.get("current_activity") if scanner_worker else None,
        "scanner_phase": scanner_stats.get("phase"),
        "scanner_queue_pending": scanner_stats.get("queue_pending"),
        "scanner_fast_inflight": scanner_stats.get("fast_inflight"),
        "scanner_heavy_inflight": scanner_stats.get("heavy_inflight"),
        "scanner_slo_activity": scanner_slo_worker.get("current_activity") if scanner_slo_worker else None,
        "scanner_slo_run_id": scanner_slo_stats.get("run_id"),
        "action_hint": metadata["action_hint"],
    }


def infer_open_incidents_from_health(
    health_snapshot: dict[str, Any],
    *,
    generated_at_utc: str,
) -> list[dict[str, Any]]:
    """Infer likely incident rows from health data when DB rows are unavailable.

    This is deliberately conservative: inferred rows are marked as
    ``health_inferred`` and opportunity p95 values are emitted as lower
    bounds from scanner staleness, not as exact DB percentiles.
    """

    scanner_endpoint = extract_endpoint_data(health_snapshot, "scanner")
    tiered = _as_dict(scanner_endpoint.get("tiered_scanning"))
    scanner_running = bool(scanner_endpoint.get("running", False))
    scanner_enabled = bool(scanner_endpoint.get("enabled", False))
    coverage_cycle_in_progress = bool(tiered.get("heavy_inflight", False)) and tiered.get(
        "full_coverage_completion_time"
    ) is None

    inferred: list[dict[str, Any]] = []

    def _append(
        metric: str,
        observed: float | None,
        *,
        severity: str,
        value_kind: str = "health_snapshot_exact",
    ) -> None:
        threshold = _DEFAULT_THRESHOLDS[metric]
        if observed is None:
            return
        metadata = _metric_metadata(metric)
        breached = observed < threshold if metadata["direction"] == "below_minimum" else observed > threshold
        if not breached:
            return
        inferred.append(
            {
                "id": f"health_inferred:{metric}",
                "metric": metric,
                "severity": severity,
                "status": "open",
                "observed_value": float(observed),
                "threshold_value": float(threshold),
                "observed_value_kind": value_kind,
                "evidence_source": "health_snapshot_inference",
                "health_inferred": True,
                "opened_at": None,
                "last_seen_at": generated_at_utc,
                "details": {
                    "scanner_running": scanner_running,
                    "scanner_enabled": scanner_enabled,
                    "coverage_cycle_in_progress": coverage_cycle_in_progress,
                    "observed_value_kind": value_kind,
                    "evidence_source": "health_snapshot_inference",
                    "health_inferred": True,
                },
            }
        )

    last_fast_scan_age = _age_seconds_since(
        scanner_endpoint.get("last_fast_scan") or tiered.get("last_fast_scan"),
        generated_at_utc,
    )
    _append("last_fast_scan_age_seconds", last_fast_scan_age, severity="critical")

    _append(
        "full_coverage_completion_time",
        _as_float(tiered.get("full_coverage_completion_time")),
        severity="warning",
    )
    _append("coverage_ratio", _as_float(tiered.get("full_snapshot_coverage_ratio")), severity="critical")

    scanner_last_scan_age = _age_seconds_since(
        scanner_endpoint.get("last_scan") or scanner_endpoint.get("last_fast_scan") or tiered.get("last_fast_scan"),
        generated_at_utc,
    )
    _append(
        "opportunity_price_age_p95",
        scanner_last_scan_age,
        severity="critical",
        value_kind="lower_bound_from_scanner_last_scan",
    )
    _append(
        "opportunity_last_detected_age_p95",
        scanner_last_scan_age,
        severity="warning",
        value_kind="lower_bound_from_scanner_last_scan",
    )
    return inferred


def _extract_scanner_slo_counts(scanner_slo_worker: dict[str, Any]) -> tuple[int, int]:
    stats = _as_dict(scanner_slo_worker.get("stats"))
    open_incidents = int(stats.get("open_incidents") or scanner_slo_worker.get("open_incidents") or 0)
    breached_metrics = int(stats.get("breached_metrics") or scanner_slo_worker.get("breached_metrics") or 0)
    return open_incidents, breached_metrics


def build_diagnostic_payload(
    *,
    health_snapshot: dict[str, Any],
    open_incidents: list[dict[str, Any]] | None,
    incident_source: dict[str, Any],
    source_paths: dict[str, str],
    generated_at_utc: str | None = None,
) -> dict[str, Any]:
    generated = generated_at_utc or utc_now_z()
    scanner_slo_worker = extract_worker_status(health_snapshot, "scanner_slo")
    scanner_worker = extract_worker_status(health_snapshot, "scanner")
    if not scanner_worker:
        scanner_worker = extract_service_status(health_snapshot, "scanner")

    reported_open_incidents, reported_breached_metrics = _extract_scanner_slo_counts(scanner_slo_worker)
    incident_inputs = [
        dict(incident)
        for incident in (open_incidents or [])
        if isinstance(incident, dict)
    ]
    incident_rows_source = "persisted"
    if not incident_inputs and reported_open_incidents > 0:
        incident_inputs = infer_open_incidents_from_health(health_snapshot, generated_at_utc=generated)
        incident_rows_source = "health_inferred"
    incident_rows = [
        build_incident_row(
            incident,
            scanner_worker=scanner_worker,
            scanner_slo_worker=scanner_slo_worker,
            generated_at_utc=generated,
        )
        for incident in incident_inputs
    ]

    if reported_open_incidents == 0 and reported_breached_metrics == 0:
        diagnostic_status = "healthy_or_no_open_incidents"
    elif incident_rows and len(incident_rows) == reported_open_incidents and incident_rows_source == "persisted":
        diagnostic_status = "explained"
    elif incident_rows and len(incident_rows) == reported_open_incidents:
        diagnostic_status = "explained_from_health_inference"
    elif incident_rows:
        diagnostic_status = "count_mismatch"
    else:
        diagnostic_status = "aggregate_only"

    safety = safety_false_payload()
    payload: dict[str, Any] = {
        "generated_at_utc": generated,
        "classification": "diagnostic_only",
        "diagnostic_status": diagnostic_status,
        "source_paths": dict(source_paths),
        "incident_source": dict(incident_source),
        "scanner_slo_summary": {
            "reported_breached_metrics": reported_breached_metrics,
            "reported_open_incidents": reported_open_incidents,
            "diagnostic_rows": len(incident_rows),
            "diagnostic_rows_source": incident_rows_source if incident_rows else "none",
            "metrics": [row["metric"] for row in incident_rows],
            "worker_activity": scanner_slo_worker.get("current_activity"),
            "worker_running": bool(scanner_slo_worker.get("running", False)),
            "worker_enabled": bool(scanner_slo_worker.get("enabled", False)),
        },
        "scanner_context": {
            "worker_running": bool(scanner_worker.get("running", False)),
            "worker_enabled": bool(scanner_worker.get("enabled", False)),
            "current_activity": scanner_worker.get("current_activity"),
            "last_run_at": scanner_worker.get("last_run_at"),
            "stats": {
                key: _as_dict(scanner_worker.get("stats")).get(key)
                for key in (
                    "phase",
                    "queue_pending",
                    "fast_inflight",
                    "heavy_inflight",
                    "full_snapshot_running",
                    "opportunities_count",
                    "last_batch_id",
                )
            },
        },
        "incident_rows": incident_rows,
        "safety": safety,
        "worker_trading_detected_from_health": worker_trading_detected_from_health(health_snapshot),
        "shadow_backtest_diagnostics_only": True,
    }
    payload.update(safety)
    return payload


def render_markdown(payload: dict[str, Any]) -> str:
    summary = _as_dict(payload.get("scanner_slo_summary"))
    safety = _as_dict(payload.get("safety"))
    rows = payload.get("incident_rows") if isinstance(payload.get("incident_rows"), list) else []
    lines = [
        "# Scanner SLO open-incident diagnostics",
        "",
        f"- generated_at_utc: {payload.get('generated_at_utc')}",
        f"- classification: {payload.get('classification')}",
        f"- diagnostic_status: {payload.get('diagnostic_status')}",
        f"- reported_breached_metrics: {summary.get('reported_breached_metrics')}",
        f"- reported_open_incidents: {summary.get('reported_open_incidents')}",
        f"- diagnostic_rows: {summary.get('diagnostic_rows')}",
        "",
        "## Safety",
    ]
    for field in SAFETY_FALSE_FIELDS:
        lines.append(f"- {field}={str(bool(safety.get(field))).lower()}")
    lines.extend(
        [
            "",
            "## Incidents",
            "",
        ]
    )
    if rows:
        lines.append(
            "| metric | severity | observed | observed_kind | threshold | direction | breach_by | failure_mode | evidence | action_hint |"
        )
        lines.append("| --- | --- | ---: | --- | ---: | --- | ---: | --- | --- | --- |")
        for row in rows:
            lines.append(
                "| {metric} | {severity} | {observed_value} | {observed_value_kind} | {threshold_value} | "
                "{breach_direction} | {breach_by} | {failure_mode} | {evidence_source} | {action_hint} |".format(**row)
            )
    else:
        lines.append(
            "No incident rows were available. The artifact preserves the aggregate breach counts and marks "
            "diagnostic_status=aggregate_only rather than hiding the degradation."
        )
    lines.extend(["", "## Sources"])
    for key, value in _as_dict(payload.get("source_paths")).items():
        lines.append(f"- {key}: {value}")
    return "\n".join(lines).rstrip() + "\n"
