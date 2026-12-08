#!/usr/bin/env python3
"""Offline diff between the desired index plan and an exported current state.

Reads two local JSON files and prints what would change. It makes no network calls.

Usage:
    python3 -I scripts/plan_diff.py --current state/current.json --desired config/desired_indexes.json
"""
import argparse
import json


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--current", required=True)
    parser.add_argument("--desired", required=True)
    args = parser.parse_args()

    with open(args.current, encoding="utf-8") as fh:
        current = json.load(fh)
    with open(args.desired, encoding="utf-8") as fh:
        desired = json.load(fh)

    existing = {i["name"]: i for i in current.get("indexes", [])}
    for idx in desired["indexes"]:
        name = idx["name"]
        if idx["action"].startswith("create"):
            status = "EXISTS ALREADY, conflict" if name in existing else "would create"
            print(f"{name}: {status} filter={idx['filter_query']} retention={idx['num_retention_days']}d limit={idx['daily_limit']}")
        else:
            print(f"{name}: {idx['action']}")

    planned = {i["name"] for i in desired["indexes"]}
    for name in existing:
        if name not in planned:
            print(f"{name}: present in Datadog but not in plan (no change proposed)")


if __name__ == "__main__":
    main()
