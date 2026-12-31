#!/usr/bin/env python3
"""Manual OSV check of the bundled Alpine package manifest.

Only public package names/versions are sent to api.osv.dev. No device or user
data is read. Exit 1 if known vulnerabilities match, 2 if verification failed.
A clean result does not prove the runtime or APK is safe; review other deps,
code, permissions, and behavior separately. Never run this as a daily job.
"""
import json
import re
import sys
from pathlib import Path
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parents[1]
MANIFEST = ROOT / "app/src/main/assets/runtime/packages.json"
OSV = "https://api.osv.dev/v1/querybatch"


def package_queries(manifest):
    branch = re.fullmatch(r"(\d+\.\d+)\.\d+", manifest["alpine"])
    if branch is None:
        raise ValueError("Unexpected Alpine release")
    grouped = {}
    for entry in manifest["packages"]:
        key = (entry.get("origin") or entry["name"], entry["version"])
        if not all(isinstance(x, str) and x for x in key):
            raise ValueError("Missing package name or version")
        grouped.setdefault(key, set()).add(entry["name"])
    if not grouped:
        raise ValueError("Package manifest is empty")
    queries = [
        {
            "package": {"ecosystem": f"Alpine:v{branch.group(1)}", "name": name},
            "version": version,
        }
        for name, version in grouped
    ]
    return grouped, queries


def summarize(grouped, response):
    results = response["results"]
    if len(results) != len(grouped):
        raise ValueError("Incomplete OSV response")
    matches = []
    for (name, version), result in zip(grouped, results):
        if result.get("next_page_token"):
            raise ValueError("Paginated response must be reviewed; refusing incomplete result")
        ids = sorted({record["id"] for record in result.get("vulns", [])})
        if ids:
            matches.append((name, version, ids))
    return matches


def run():
    try:
        grouped, queries = package_queries(json.loads(MANIFEST.read_text(encoding="utf-8")))
        request = Request(
            OSV, data=json.dumps({"queries": queries}).encode(),
            headers={"Content-Type": "application/json"}, method="POST",
        )
        with urlopen(request, timeout=30) as response:
            if response.geturl() != OSV:
                raise ValueError("Unexpected OSV endpoint")
            matches = summarize(grouped, json.load(response))
        print(f"Checked {len(grouped)} Alpine source-package/version pairs.")
        if not matches:
            print("No matching OSV advisories; other security gates still apply.")
            return 0
        unique = set()
        for origin, version, ids in matches:
            unique.update(ids)
            print(f"{origin} {version}: {len(ids)} matches ({', '.join(ids)})")
        print(f"{len(matches)} affected package/version groups; {len(unique)} unique advisories.")
        print("Review and resolve before personal deployment.")
        return 1
    except (OSError, ValueError, KeyError, TypeError) as exc:
        print(f"Unable to complete OSV check: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(run())
