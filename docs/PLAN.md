# Per-environment log indexes and vital log metrics

Status: draft plan. Nothing was written to Datadog. Every change below is a proposal.
Evidence date: 2026-12-08, read through the Datadog MCP server (read-only tools only).

## 1. Current state (observed)

Index evaluation order, from `list_datadog_log_indexes`:

| Order | Index | Filter | Retention | Daily limit | Exclusions |
|---|---|---|---|---|---|
| 1 | mmcorp-prd-critical | `env:prd status:(emergency OR alert OR critical OR error OR warn)` | 15 d | 2,500,000 | 5 |
| 2 | mmcorp-prd-operational | `env:prd (status:notice OR (source:otlp_log_ingestion -service:services-audit-server))` | 15 d | 10,000,000 | 3 |
| 3 | main | none (catch-all) | 15 d | none | 22 |

Source: `list_datadog_log_indexes`, then `get_datadog_log_index` for each index.

`env:*` tag values in logs, from `aggregateLogs` (read-only, `groupBy env`):

| env | Stored logs, last 7 d | Stored logs, last 30 d |
|---|---|---|
| prd | 24,060,137 | 52,381,473 |
| pre | 7,830,484 | 17,039,016 |
| int | 1,116,367 | 2,507,131 |
| trn | 269,439 | 690,904 |
| none | 18 | 18 |

Legacy env values named in `main` exclusions (test5, integration, production, test1-batch, test1-int, integration-batch, production-batch, production-int, mc-int, devops) returned zero logs over 30 days. Treat them as stale. Confirm with the team before removing them.

Untagged logs (no `env:*`): 410,931 over 7 days. Top services: cloudwatch 172,654; postgresql 131,009; vpc 91,931; glue 11,446; rds 3,891.

Pipelines, from `list_datadog_log_pipelines` and `get_datadog_log_pipeline`:
- None of the pipelines I read (EAF, corbas, OTEL serverless enrichment, `40 | k8s | shared | parse timings`) sets or changes the `env` tag. The `env` tag therefore comes from upstream ingestion. Inferred from the pipeline definitions; I did not check the agents or collectors that set it.
- `40 | k8s | shared | parse timings` extracts `cfg.env` from message text. That is a different attribute from the `env` tag.

## 2. Proposed per-environment indexes

Desired state is in `config/desired_indexes.json`. Summary:

| Index | Action | Filter | Retention (proposal) | Daily limit (proposal) |
|---|---|---|---|---|
| mmcorp-prd-critical | keep | unchanged | 15 d | 2.5M |
| mmcorp-prd-operational | keep | unchanged | 15 d | 10M |
| mmcorp-pre | create | `env:pre` | 7 d | 2M |
| mmcorp-int | create | `env:int` | 7 d | 500k |
| mmcorp-trn | create | `env:trn` | 7 d | 100k |
| mmcorp-noenv | create | `-env:*` | 15 d | 500k |
| main | keep as catch-all, move below the new indexes | none | 15 d | none |

Basis for the limits (inferred): each limit is roughly 1.5 to 2 times the observed 7-day average per day. pre averages about 1.1M per day, so 2M. int averages about 160k per day, so 500k. trn averages about 38k per day, so 100k. Stored counts are not ingest volume, so check before fixing a limit.

Notes that matter for the change:
- Keep the `service:k8s-events` exclusion with `sample_rate: 0` as the first exclusion in each new env index. It is first in `main` and is labelled "must stay above env filters". Without it, the 95% env exclusions would drop k8s events.
- Carry over the env-specific exclusions from `main` into the new indexes. Then `main` no longer needs them. Remove them from `main` only in a later, separately approved change.
- Index order matters. The new per-env indexes must sit above `main`. Use `move_datadog_log_index` for that, and only with explicit approval.
- Retention of 7 d for pre, int and trn is my proposal, not a current setting. Confirm it with the team. Retention is a cost and compliance choice.

## 3. Proposed vital metrics (log-based)

Full queries and observed 7-day match counts are in `config/proposed_metrics.json`. Every query was run once as a read-only count on 2026-12-08.

1. `mmcorp.logs.prd.error_or_worse` (count, by service): `env:prd status:(emergency OR alert OR critical OR error)`. 1,262,698 matches over 7 days. Primary production error signal.
2. `mmcorp.logs.pre.error_or_worse` (count, by service): 26,013 matches.
3. `mmcorp.logs.int.error_or_worse` (count, by service): 3,938 matches.
4. `mmcorp.logs.trn.error_or_worse` (count, by service): 425 matches.
5. `mmcorp.logs.prd.warn` (count, by service): 3,407,343 matches. Very high. Use it to track noise, not to alert on.
6. `mmcorp.logs.noenv` (count, by service): `-env:*`. 410,931 matches. Governance metric. Target is zero.
7. `mmcorp.corbas.error_kind` (count, by `error.kind`): `source:corbas @error.kind:*`. 2,630 matches. Uses the `error.kind` attribute from the corbas pipeline.
8. `mmcorp.k8s.complete_timing.duration` (distribution of `@duration`, by service): `source:otlp_log_ingestion @duration:* @http.url:*`. 5,143,892 matches. Latency from COMPLETE lines extracted by `40 | k8s | shared | parse timings`. Unverified: whether these logs carry an `env` tag, so do not group by env yet. Do not group by `http.url`, which is high cardinality.

Limitation: a log-based metric counts only logs ingested after it is created. The 7-day counts above show what the queries match, not what the metrics would have recorded.

Derived or dashboard metrics that would need the metric catalog: the built-in index usage metrics. I did not verify their names, so they are not in the proposal.

## 4. Automation scripts (no write calls)

| File | What it does | Network |
|---|---|---|
| `scripts/export_current_state.py` | GET `/api/v1/logs/indexes` and `/api/v1/logs/config/pipelines` into a local JSON file | GET only |
| `scripts/plan_diff.py` | Diffs the desired plan against an exported state file | None |
| `scripts/build_payloads.py` | Writes request bodies for the new indexes to `payloads/`. It does not send them | None |

No script calls POST, PUT, PATCH or DELETE. The apply step is deliberately absent. A future apply step needs a separate approval and should use `payloads/` as its input.

## 5. Facts I could not verify

- The `env` tag source: which agent, collector or Lambda sets it, and whether the untagged AWS logs (cloudwatch, postgresql, vpc, glue, rds) can be tagged at source.
- Whether legacy env values (test5, integration, production and others) are truly retired, or only absent from the last 30 days.
- Whether the 2.5M and 10M daily limits on the prd indexes are right. I did not check daily-limit usage or rate-limit history.
- Whether the `main` exclusion filters currently drop data the team relies on.
- Whether log-based metric creation counts against any quota or cost for this account. I did not check.
- The 18 logs tagged `env:none`. I did not inspect them.
- The Datadog API and MCP behaviour behind the proposed `sample_rate` semantics. I read the semantics from the tool descriptions, not from live testing.
