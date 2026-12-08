#!/usr/bin/env python3
"""Build the JSON request bodies that a future apply step would send.

This script writes files only. It sends no request to Datadog.
Review the output by hand before any future apply step is approved.

Usage:
    python3 -I scripts/build_payloads.py --desired config/desired_indexes.json --out payloads/
"""
import argparse
import json
import os


def index_payload(idx):
    body = {
        "name": idx["name"],
        "filter": {"query": idx["filter_query"]},
        "num_retention_days": idx["num_retention_days"],
        "daily_limit": idx["daily_limit"],
        "exclusion_filters": [
            {"name": f["name"], "is_enabled": True, "filter": {"query": f["query"], "sample_rate": f["sample_rate"]}}
            for f in idx.get("carry_over_exclusion_filters_from_main", [])
        ],
    }
    return body


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--desired", required=True)
    parser.add_argument("--out", required=True)
    args = parser.parse_args()

    with open(args.desired, encoding="utf-8") as fh:
        desired = json.load(fh)

    os.makedirs(args.out, exist_ok=True)
    for idx in desired["indexes"]:
        if not idx["action"].startswith("create"):
            continue
        path = os.path.join(args.out, f"create-index-{idx['name']}.json")
        with open(path, "w", encoding="utf-8") as fh:
            json.dump(index_payload(idx), fh, indent=2)
        print(f"wrote {path} (not sent)")


if __name__ == "__main__":
    main()
