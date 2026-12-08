#!/usr/bin/env python3
"""Build request bodies that replicate the prd log indexes for other env:* values.

Reads config/prd_reference_indexes.json (observed prd definitions) and writes one
JSON body per new index to payloads/. It sends NOTHING to Datadog.

For each env in --envs, the prd index's env:prd filter is swapped for env:<env>.
Everything else (status clauses, exclusion filters, retention, daily limit) is
copied as observed. Retention and daily limit are inherited, not sized per env.

Usage:
    python3 -I scripts/build_env_replica_payloads.py \
        --reference config/prd_reference_indexes.json \
        --envs pre int trn \
        --out payloads/
"""
import argparse
import json
import os


def replicate(ref_index, env):
    old = "env:prd"
    if old not in ref_index["filter_query"]:
        raise ValueError(f"{ref_index['name']}: expected '{old}' in filter_query")
    name = ref_index["name"].replace("-prd-", f"-{env}-", 1)
    body = {
        "index_name": name,
        "filter_query": ref_index["filter_query"].replace(old, f"env:{env}", 1),
        "num_retention_days": ref_index["num_retention_days"],
        "daily_limit": ref_index["daily_limit"],
        "exclusion_filters": [
            {
                "name": f["name"],
                "query": f["query"],
                "sample_rate": f["sample_rate"],
                "is_enabled": f.get("is_enabled", True),
            }
            for f in ref_index["exclusion_filters"]
        ],
    }
    return body


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--reference", required=True)
    parser.add_argument("--envs", nargs="+", required=True)
    parser.add_argument("--out", required=True)
    args = parser.parse_args()

    with open(args.reference, encoding="utf-8") as fh:
        ref = json.load(fh)

    os.makedirs(args.out, exist_ok=True)
    for env in args.envs:
        for idx in ref["indexes"]:
            body = replicate(idx, env)
            path = os.path.join(args.out, f"upsert-{body['index_name']}.json")
            with open(path, "w", encoding="utf-8") as fh:
                json.dump(body, fh, indent=2)
                fh.write("\n")
            print(f"wrote {path} (not sent)")


if __name__ == "__main__":
    main()
