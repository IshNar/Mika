#!/usr/bin/env python3
"""Manual OSV check of the bundled Alpine manifest and planned PyPI wheel lock.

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
PIP_LOCK = ROOT / "tools/sandbox/runtime/pip-requires.lock"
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


def pypi_queries(lock):
    if lock["spec"] != "mika.pip-requires/v1":
        raise ValueError("Unexpected PyPI wheel lock format")
    grouped = {}
    for entry in lock["wheels"]:
        name, version = entry["pkg"], entry["version"]
        if not all(isinstance(x, str) and x for x in (name, version)):
            raise ValueError("Missing wheel package name or version")
        name = re.sub(r"[-_.]+", "-", name).lower()
        grouped.setdefault((name, version), set()).add(entry["filename"])
    if not grouped:
        raise ValueError("PyPI wheel lock is empty")
    return grouped, [
        {"package": {"ecosystem": "PyPI", "name": name}, "version": version}
        for name, version in grouped
    ]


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


def query_inventory(grouped, queries):
    request = Request(
        OSV, data=json.dumps({"queries": queries}).encode(),
        headers={"Content-Type": "application/json"}, method="POST",
    )
    with urlopen(request, timeout=30) as response:
        if response.geturl() != OSV:
            raise ValueError("Unexpected OSV endpoint")
        return summarize(grouped, json.load(response))


def run():
    try:
        inventories = [
            ("Alpine source-package manifest", package_queries(json.loads(MANIFEST.read_text(encoding="utf-8")))),
            ("PyPI planned wheel lock (not installed inventory)", pypi_queries(json.loads(PIP_LOCK.read_text(encoding="utf-8")))),
        ]
        affected = False
        for label, (grouped, queries) in inventories:
            matches = query_inventory(grouped, queries)
            print(f"Checked {len(grouped)} {label} package/version pairs.")
            unique = set()
            for origin, version, ids in matches:
                unique.update(ids)
                print(f"{origin} {version}: {len(ids)} matches ({', '.join(ids)})")
            print(f"{len(matches)} affected package/version groups; {len(unique)} unique advisories.")
            affected = affected or bool(matches)
        if affected:
            print("Review and resolve before personal deployment.")
            return 1
        print("No matching OSV advisories; other security gates still apply.")
        return 0
    except (OSError, ValueError, KeyError, TypeError) as exc:
        print(f"Unable to complete OSV check: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(run())
