# AGENTS.md — Homerun Polymarket Shadow Research Worktree

This worktree is for Hermes/Codex/OMX autonomous research development only.

## Absolute safety rules

- LIVE TRADING IS FORBIDDEN.
- Do not start, enable, modify, or rely on `worker-trading` for live orders.
- Do not place/cancel/submit real Polymarket orders.
- Do not add wallet private keys, Polymarket L2 API keys, private API secrets, or signing credentials.
- Do not print, read aloud, commit, or transform secret values from `.env`, `secrets/`, Docker env, or logs.
- If a task appears to require secrets or live order submission, stop and report that explicit user approval is required.

## Allowed modes

- Read-only scans and market discovery.
- Shadow-only signal logger.
- Hypothetical order logger.
- Backtest/shadow-forward integration code that never touches live order submission.
- Dry-run adapters that write JSONL/Parquet/SQLite evidence under `/opt/polymarket-lab/autoresearch` or `/opt/polymarket-lab/data`.

## Required implementation defaults

- Default mode must be `shadow`, `dry_run`, or `backtest`; never `live`.
- Any new runtime must fail closed if mode is not explicitly shadow/backtest.
- Any live-capable surface must require a separate explicit user approval gate.
- Add kill-switch/risk-limit placeholders before any future promotion discussion.
- Keep worker-trading stopped unless user explicitly authorizes a future live phase.

## Worktree / git rules

- This is the only allowed Homerun edit surface for Phase 0.
- Do not edit `/opt/polymarket-lab/repos/homerun` directly.
- Branch name: `hermes/20260504-phase0-homerun`.
- Push only to remote `cabbala` when requested by Hermes after review.
- Review `git diff` and run focused tests/smokes before reporting success.

## Research roadmap

1. Reward Market Scanner foundation.
2. Shadow signal logger / hypothetical order logger.
3. Microprice shadow features.
4. Volatility Spike Deep Limit Maker shadow features.
5. low-fill-probability liquidity-reward maker shadow features.

Promotion to live trading is out of scope for this worktree and requires a separate user approval.
