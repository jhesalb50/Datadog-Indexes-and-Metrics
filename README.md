# Datadog per-environment log indexes and vital metrics (plan)

Read [docs/PLAN.md](docs/PLAN.md) first. It holds the observed state, the proposal, and the facts that could not be verified.

- `config/desired_indexes.json`: target index layout and carried-over exclusions.
- `config/proposed_metrics.json`: proposed log-based metrics, each with its query and observed 7-day match count.
- `scripts/export_current_state.py`: read-only export (GET only).
- `scripts/plan_diff.py`: offline diff of plan against an export.
- `scripts/build_payloads.py`: writes payload files; sends nothing.

Nothing in this repository writes to Datadog. Any apply step needs separate approval.

```
export DD_API_KEY=... DD_APP_KEY=... DD_SITE=datadoghq.com
python3 -I scripts/export_current_state.py --out state/current.json
python3 -I scripts/plan_diff.py --current state/current.json --desired config/desired_indexes.json
python3 -I scripts/build_payloads.py --desired config/desired_indexes.json --out payloads/
```

Do not commit `state/` or `payloads/` if they contain account identifiers.
