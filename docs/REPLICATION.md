# Replicate the prd log indexes for pre, int and trn

Status: payloads built, nothing applied. The Datadog MCP server refused the one write attempted (HTTP 403 Forbidden), so no index exists yet.

Evidence date: 2026-12-08. Reads were done through the Datadog MCP (read-only tools).

## 1. What was read (observed)

| Tool call | Result |
|---|---|
| `list_datadog_log_indexes` | Order: `mmcorp-prd-critical`, `mmcorp-prd-operational`, `main`. No pre, int or trn index exists. |
| `get_datadog_log_index` mmcorp-prd-critical | Filter `env:prd status:(emergency OR alert OR critical OR error OR warn)`, 15-day retention, daily limit 2,500,000, 5 exclusion filters. |
| `get_datadog_log_index` mmcorp-prd-operational | Filter `env:prd (status:notice OR (source:otlp_log_ingestion -service:services-audit-server))`, 15-day retention, daily limit 10,000,000, 3 exclusion filters. |
| `analyze_datadog_logs` (SQL, last 1 day, `GROUP BY env`) | prd, pre, int, trn, and `none`, plus an empty value. |

The full exclusion filters are in `config/prd_reference_indexes.json`. They were read from the index definitions, not from the screenshot.

## 2. What will be created

Six indexes, two per environment. Each one copies its prd counterpart with `env:prd` swapped for the new env. Status clauses, exclusion filters, retention and daily limit are copied unchanged.

| Index | Filter | Retention | Daily limit | Exclusions |
|---|---|---|---|---|
| mmcorp-pre-critical | `env:pre status:(emergency OR alert OR critical OR error OR warn)` | 15 d | 2,500,000 | 5 |
| mmcorp-pre-operational | `env:pre (status:notice OR (source:otlp_log_ingestion -service:services-audit-server))` | 15 d | 10,000,000 | 3 |
| mmcorp-int-critical | `env:int status:(...)` | 15 d | 2,500,000 | 5 |
| mmcorp-int-operational | `env:int (...)` | 15 d | 10,000,000 | 3 |
| mmcorp-trn-critical | `env:trn status:(...)` | 15 d | 2,500,000 | 5 |
| mmcorp-trn-operational | `env:trn (...)` | 15 d | 10,000,000 | 3 |

Payloads: `payloads/upsert-<index>.json`, built by `scripts/build_env_replica_payloads.py`. Nothing is sent.

Inferred, not verified:
- Daily limits are copied from prd. Last day's volume was about 1.39M logs for pre, 178k for int and 39k for trn (all statuses, from `analyze_datadog_logs`). The 10M operational limit is far above what trn or int send, so a per-env limit may be better. This needs a decision.
- The prd exclusion filters name specific services (reportserver, cacapp, glue, newbusiness, reportingservices-ack, services-configuration-server, static-content). They are copied as-is, so they also apply to the replicas. Some may not exist in pre, int or trn. The copies are harmless if so.

## 3. Where this differs from the earlier draft

`docs/PLAN.md` (merged, read-only) proposed `mmcorp-pre`, `mmcorp-int`, `mmcorp-trn` and an untagged `mmcorp-noenv` index, with 7-day retention and different exclusions. That draft did not match this request, which asked for the two prd indexes to be copied per env. This document follows the request. The untagged index is not included.

## 4. Apply steps (not run)

These need a credential with MCP write access. The current credential does not have it.

1. Create each index with `upsert_datadog_log_index` using its payload. Field mapping: `index_name`, `filter_query`, `num_retention_days`, `daily_limit`, `exclusion_filters`.
2. Read each index back with `get_datadog_log_index` and compare with its payload.
3. Move each new index above `main` with `move_datadog_log_index` (`before_index_name: main`). New indexes may not evaluate above `main`, so check the list order after each move.
4. Run `list_datadog_log_indexes` and confirm the final order: prd-critical, prd-operational, the six new indexes, then `main`.

Do not delete or edit existing indexes. Removing the `env:pre`, `env:int` and `env:trn` exclusions from `main` is a separate change.

## 5. Write attempt (2026-12-08)

`upsert_datadog_log_index` for `mmcorp-pre-critical` returned:

`Error POSTing to endpoint: MCP server returned 403 Forbidden.`

The Datadog MCP instructions say this credential lacks `mcp_write` and the organization has MCP Write Access disabled. No other write was tried, and no workaround was attempted.

## 6. Suggested metrics

Each metric below is a log-based metric query. The counts are the 7-day matches recorded in `config/proposed_metrics.json` (read-only count, 2026-12-08). Log-based metrics count only logs ingested after they are created.

| Metric | Query | 7-day matches |
|---|---|---|
| `mmcorp.logs.prd.error_or_worse` (by service) | `env:prd status:(emergency OR alert OR critical OR error)` | 1,262,698 |
| `mmcorp.logs.pre.error_or_worse` (by service) | `env:pre status:(emergency OR alert OR critical OR error)` | 26,013 |
| `mmcorp.logs.int.error_or_worse` (by service) | `env:int status:(emergency OR alert OR critical OR error)` | 3,938 |
| `mmcorp.logs.trn.error_or_worse` (by service) | `env:trn status:(emergency OR alert OR critical OR error)` | 425 |
| `mmcorp.logs.noenv` (by service) | `-env:*` | 410,931 |

Metric names were checked with `search_datadog_metrics`. Index usage was checked with `get_datadog_metric` on `datadog.estimated_usage.logs.ingested_events` grouped by `index_name`. It returned only `N/A`, so the metric cannot yet split usage per index. That is why no per-index usage metric is suggested.

Source of the queries and counts: `config/proposed_metrics.json` in this repository (from the earlier read-only plan).

## 7. Open questions for the owner

1. Should the per-env daily limits match prd, or be sized per env?
2. Should the untagged `-env:*` index from the earlier plan be added as well?
3. Can the write credential be given MCP write access, so the six indexes can be created?
