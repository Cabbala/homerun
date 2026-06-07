#!/usr/bin/env python3
"""Generate a read-only Scanner SLO open-incident diagnostics report."""

from __future__ import annotations

import argparse
import asyncio
import sys
from pathlib import Path
from typing import Any


REPO_ROOT = Path(__file__).resolve().parents[2]
BACKEND_ROOT = REPO_ROOT / "backend"
if str(BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(BACKEND_ROOT))

from services.scanner_slo_diagnostics import (  # noqa: E402
    build_diagnostic_payload,
    read_json_file,
    render_markdown,
    utc_now_z,
    write_json_file,
)


DEFAULT_REPORT_ROOT = Path("/opt/polymarket-lab/reports/scanner_slo_diagnostics")


async def _load_open_incidents_from_db(timeout_seconds: float) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    async def _query() -> list[dict[str, Any]]:
        from models.database import AsyncSessionLocal
        from services.shared_state import list_open_scanner_slo_incidents

        async with AsyncSessionLocal() as session:
            return await list_open_scanner_slo_incidents(session)

    try:
        rows = await asyncio.wait_for(_query(), timeout=max(0.1, float(timeout_seconds)))
        return rows, {
            "type": "database",
            "status": "available",
            "open_incident_rows": len(rows),
            "read_only": True,
        }
    except Exception as exc:
        return [], {
            "type": "database",
            "status": "unavailable",
            "error_type": type(exc).__name__,
            "open_incident_rows": 0,
            "read_only": True,
        }


def _timestamped_out_dir(base_dir: Path, generated_at_utc: str) -> Path:
    stamp = generated_at_utc.replace("-", "").replace(":", "").replace("Z", "Z")
    return base_dir / stamp


def build_arg_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description=(
            "Build a shadow/backtest-only Scanner SLO open-incident diagnostics artifact from a health JSON "
            "snapshot, optionally enriched by persisted scanner_slo_incidents rows."
        )
    )
    parser.add_argument("--health-json", required=True, type=Path, help="Path to a Homerun health snapshot JSON.")
    parser.add_argument(
        "--out-dir",
        type=Path,
        default=None,
        help="Directory for scanner_slo_open_incidents.{json,md}; defaults under /opt/polymarket-lab/reports.",
    )
    parser.add_argument(
        "--skip-db",
        action="store_true",
        help="Skip persisted incident enrichment and emit aggregate-only diagnostics from the health JSON.",
    )
    parser.add_argument(
        "--db-timeout-seconds",
        type=float,
        default=3.0,
        help="Read-only DB enrichment timeout.",
    )
    return parser


async def async_main(argv: list[str] | None = None) -> int:
    args = build_arg_parser().parse_args(argv)
    generated_at_utc = utc_now_z()
    out_dir = args.out_dir or _timestamped_out_dir(DEFAULT_REPORT_ROOT, generated_at_utc)
    out_dir.mkdir(parents=True, exist_ok=True)

    health_snapshot = read_json_file(args.health_json)
    source_paths = {"health_json": str(args.health_json)}
    if args.skip_db:
        open_incidents: list[dict[str, Any]] = []
        incident_source = {
            "type": "health_snapshot",
            "status": "db_skipped",
            "open_incident_rows": 0,
            "read_only": True,
        }
    else:
        open_incidents, incident_source = await _load_open_incidents_from_db(args.db_timeout_seconds)

    payload = build_diagnostic_payload(
        health_snapshot=health_snapshot,
        open_incidents=open_incidents,
        incident_source=incident_source,
        source_paths=source_paths,
        generated_at_utc=generated_at_utc,
    )

    json_path = out_dir / "scanner_slo_open_incidents.json"
    md_path = out_dir / "scanner_slo_open_incidents.md"
    write_json_file(json_path, payload)
    md_path.write_text(render_markdown(payload), encoding="utf-8")

    print(f"JSON: {json_path}")
    print(f"Markdown: {md_path}")
    print(f"diagnostic_status={payload.get('diagnostic_status')}")
    return 0


def main() -> int:
    return asyncio.run(async_main())


if __name__ == "__main__":
    raise SystemExit(main())
