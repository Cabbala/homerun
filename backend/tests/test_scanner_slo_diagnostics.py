from services.scanner_slo_diagnostics import (
    SAFETY_FALSE_FIELDS,
    build_diagnostic_payload,
    render_markdown,
)


def _health_snapshot(*, open_incidents=3, breached_metrics=3):
    return {
        "docker_ps": {
            "exit_code": 0,
            "output": "homerun-worker-shadow-scanner\tUp 4 days\t8000/tcp\nhomerun-backend\tUp 4 days\n",
        },
        "endpoints": {
            "detailed": {
                "data": {
                    "services": {
                        "workers": {
                            "scanner_slo": {
                                "worker_name": "scanner_slo",
                                "running": True,
                                "enabled": True,
                                "current_activity": (
                                    f"Scanner SLO evaluated: {breached_metrics} breached metrics, "
                                    f"{open_incidents} open incidents."
                                ),
                                "stats": {
                                    "open_incidents": open_incidents,
                                    "breached_metrics": breached_metrics,
                                    "run_id": "run-123",
                                },
                            },
                            "scanner": {
                                "worker_name": "scanner",
                                "running": True,
                                "enabled": True,
                                "current_activity": "Fast scan: preparing market batch...",
                                "last_run_at": "2026-06-07T12:30:03Z",
                                "stats": {
                                    "phase": "fast_scan",
                                    "queue_pending": 131,
                                    "fast_inflight": True,
                                    "heavy_inflight": False,
                                    "full_snapshot_running": False,
                                    "opportunities_count": 28,
                                },
                            },
                        }
                    }
                }
            }
        },
    }


def _incidents():
    return [
        {
            "id": "i1",
            "metric": "last_fast_scan_age_seconds",
            "severity": "critical",
            "status": "open",
            "observed_value": 360.0,
            "threshold_value": 120.0,
            "details": {
                "scanner_running": True,
                "scanner_enabled": True,
                "coverage_cycle_in_progress": False,
            },
            "opened_at": "2026-06-07T12:00:00Z",
            "last_seen_at": "2026-06-07T12:30:00Z",
        },
        {
            "id": "i2",
            "metric": "opportunity_price_age_p95",
            "severity": "critical",
            "status": "open",
            "observed_value": 900.0,
            "threshold_value": 60.0,
            "details": {
                "scanner_running": True,
                "scanner_enabled": True,
                "coverage_cycle_in_progress": False,
            },
            "opened_at": "2026-06-07T12:10:00Z",
            "last_seen_at": "2026-06-07T12:30:00Z",
        },
        {
            "id": "i3",
            "metric": "coverage_ratio",
            "severity": "critical",
            "status": "open",
            "observed_value": 0.85,
            "threshold_value": 0.95,
            "details": {
                "scanner_running": True,
                "scanner_enabled": True,
                "coverage_cycle_in_progress": False,
            },
            "opened_at": "2026-06-07T12:20:00Z",
            "last_seen_at": "2026-06-07T12:30:00Z",
        },
    ]


def test_payload_explains_open_incidents_with_actionable_rows():
    payload = build_diagnostic_payload(
        health_snapshot=_health_snapshot(),
        open_incidents=_incidents(),
        incident_source={"type": "database", "status": "available", "read_only": True},
        source_paths={"health_json": "/tmp/health.json"},
        generated_at_utc="2026-06-07T12:31:00Z",
    )

    assert payload["classification"] == "diagnostic_only"
    assert payload["diagnostic_status"] == "explained"
    assert payload["scanner_slo_summary"]["reported_breached_metrics"] == 3
    assert payload["scanner_slo_summary"]["reported_open_incidents"] == 3
    assert payload["scanner_slo_summary"]["diagnostic_rows"] == 3

    by_metric = {row["metric"]: row for row in payload["incident_rows"]}
    assert by_metric["last_fast_scan_age_seconds"]["failure_mode"] == "fast_scan_stale"
    assert by_metric["last_fast_scan_age_seconds"]["breach_by"] == 240.0
    assert by_metric["opportunity_price_age_p95"]["failure_mode"] == "opportunity_prices_stale"
    assert by_metric["coverage_ratio"]["breach_direction"] == "below_minimum"
    assert by_metric["coverage_ratio"]["breach_by"] == 0.1
    assert by_metric["coverage_ratio"]["scanner_queue_pending"] == 131


def test_payload_includes_explicit_false_safety_booleans_top_level_and_nested():
    payload = build_diagnostic_payload(
        health_snapshot=_health_snapshot(),
        open_incidents=_incidents(),
        incident_source={"type": "database", "status": "available", "read_only": True},
        source_paths={"health_json": "/tmp/health.json"},
        generated_at_utc="2026-06-07T12:31:00Z",
    )

    for field in SAFETY_FALSE_FIELDS:
        assert payload[field] is False
        assert payload["safety"][field] is False

    assert payload["worker_trading_detected_from_health"] is False
    assert payload["shadow_backtest_diagnostics_only"] is True


def test_aggregate_only_preserves_breach_without_fabricating_rows():
    payload = build_diagnostic_payload(
        health_snapshot=_health_snapshot(),
        open_incidents=[],
        incident_source={"type": "database", "status": "unavailable", "read_only": True},
        source_paths={"health_json": "/tmp/health.json"},
        generated_at_utc="2026-06-07T12:31:00Z",
    )
    markdown = render_markdown(payload)

    assert payload["diagnostic_status"] == "aggregate_only"
    assert payload["scanner_slo_summary"]["reported_open_incidents"] == 3
    assert payload["incident_rows"] == []
    assert "diagnostic_status=aggregate_only" in markdown
    assert "orders_submitted=false" in markdown


def test_health_inference_explains_three_stale_scanner_incidents_without_db_rows():
    health = _health_snapshot()
    health["endpoints"]["scanner"] = {
        "data": {
            "running": True,
            "enabled": True,
            "last_scan": "2026-06-02T21:20:44.144019Z",
            "last_fast_scan": "2026-06-02T21:20:44.144019Z",
            "tiered_scanning": {
                "full_coverage_completion_time": 155.133,
                "full_snapshot_coverage_ratio": 1.0,
                "heavy_inflight": False,
            },
        }
    }

    payload = build_diagnostic_payload(
        health_snapshot=health,
        open_incidents=[],
        incident_source={"type": "database", "status": "unavailable", "read_only": True},
        source_paths={"health_json": "/tmp/health.json"},
        generated_at_utc="2026-06-07T12:31:00Z",
    )

    assert payload["diagnostic_status"] == "explained_from_health_inference"
    assert payload["scanner_slo_summary"]["diagnostic_rows_source"] == "health_inferred"
    assert payload["scanner_slo_summary"]["diagnostic_rows"] == 3

    by_metric = {row["metric"]: row for row in payload["incident_rows"]}
    assert set(by_metric) == {
        "last_fast_scan_age_seconds",
        "opportunity_price_age_p95",
        "opportunity_last_detected_age_p95",
    }
    assert by_metric["last_fast_scan_age_seconds"]["observed_value_kind"] == "health_snapshot_exact"
    assert by_metric["opportunity_price_age_p95"]["observed_value_kind"] == "lower_bound_from_scanner_last_scan"
    assert by_metric["opportunity_last_detected_age_p95"]["health_inferred"] is True
