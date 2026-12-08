#!/usr/bin/env python3
"""Read-only export of Datadog log indexes and pipelines.

Uses GET requests only. Nothing is created, updated, moved or deleted.

Usage:
    DD_API_KEY=... DD_APP_KEY=... DD_SITE=datadoghq.com \
        python3 -I scripts/export_current_state.py --out state/current.json

The app key needs read scopes for logs indexes and log pipelines.
"""
import argparse
import json
import os
import sys
import urllib.request

READ_ONLY_PATHS = {
    "indexes": "/api/v1/logs/indexes",
    "pipelines": "/api/v1/logs/config/pipelines",
}


def get(site, path, api_key, app_key):
    req = urllib.request.Request(
        f"https://api.{site}{path}",
        method="GET",
        headers={"DD-API-KEY": api_key, "DD-APPLICATION-KEY": app_key, "Accept": "application/json"},
    )
    with urllib.request.urlopen(req, timeout=30) as resp:  # GET only
        return json.loads(resp.read().decode("utf-8"))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", required=True)
    args = parser.parse_args()

    api_key = os.environ.get("DD_API_KEY")
    app_key = os.environ.get("DD_APP_KEY")
    site = os.environ.get("DD_SITE", "datadoghq.com")
    if not api_key or not app_key:
        sys.exit("DD_API_KEY and DD_APP_KEY must be set")

    state = {name: get(site, path, api_key, app_key) for name, path in READ_ONLY_PATHS.items()}
    with open(args.out, "w", encoding="utf-8") as fh:
        json.dump(state, fh, indent=2)
    print(f"wrote {args.out}")


if __name__ == "__main__":
    main()
