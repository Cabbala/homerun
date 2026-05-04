# Polymarket Autonomous Research Roadmap

## Phase 0 — environment and guardrails

- Worktree-only edits.
- AGENTS.md safety rules.
- Shadow-only implementation guide.
- Codex/OMX smoke test.
- Data/report directory plan.

## Phase 1 — Reward Market Scanner

Shared scanner for:
- Microprice optimizer market selection.
- Volatility Spike Deep Limit Maker market selection.
- low-fill-probability liquidity-reward maker selection.

Initial outputs:
- ranked market JSONL
- human summary
- reproducible scan manifest

## Phase 2 — Microprice

PMBT:
- microprice feature/optimizer/backtest batch.

Homerun:
- shadow signal logger using PMBT-derived parameters.

## Phase 3 — Volatility Spike Deep Limit Maker

PMBT:
- volatility regime detector
- deep limit placement simulation

Homerun:
- shadow hypothetical order logger for deep maker intents

## Phase 4 — low-fill-probability liquidity-reward maker

PMBT:
- reward approximation and fill-probability scoring

Homerun:
- shadow tracking of reward-eligible quotes without real submission

## Live promotion

Out of scope. Requires separate user approval after evidence review.
