#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Independently check the exact Alpine package inventory with trusted host apk-tools.

No package source is fetched or installed. The installed database is copied into
a temporary root, every concrete package version is pinned, and Alpine's own
solver runs in simulation mode with an empty repository list and no network,
cache or scripts. This checks metadata consistency, not actual payloads, Android
PRoot compatibility, security advisories, or runtime behavior.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tarfile
import tempfile

DB_PATH = "lib/apk/db/installed"
MAX_DB = 32 * 1024 * 1024


def package_map(db):
    versions = {}
    for block in db.decode("utf-8").split("\n\n"):
        if not block.strip():
            continue
        fields = {}
        for line in block.splitlines():
            if len(line) > 2 and line[1] == ":" and line[0] in "PVA":
                if line[0] in fields:
                    raise ValueError(f"duplicate database field {line[0]}")
                fields[line[0]] = line[2:]
        name, version = fields.get("P", ""), fields.get("V", "")
        if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.+-]*", name):
            raise ValueError(f"invalid package name {name!r}")
        if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.+~-]*", version):
            raise ValueError(f"invalid version for {name}: {version!r}")
        if fields.get("A") not in {"aarch64", "noarch"}:
            raise ValueError(f"not an ARM64/noarch package: {name}")
        if name in versions:
            raise ValueError(f"duplicate installed package: {name}")
        versions[name] = version
    if not versions:
        raise ValueError("empty installed database")
    return versions


def archive_database(archive, expected_sha):
    with archive.open("rb") as f:
        actual = hashlib.file_digest(f, "sha256").hexdigest() if hasattr(hashlib, "file_digest") else None
        if actual is None:  # Python 3.9/3.10
            h = hashlib.sha256()
            for data in iter(lambda: f.read(1 << 20), b""):
                h.update(data)
            actual = h.hexdigest()
    if actual != expected_sha:
        raise ValueError(f"archive SHA-256 mismatch: {actual}")
    db = None
    with tarfile.open(archive, "r:*") as t:
        for member in t:
            if member.name.removeprefix("./") != DB_PATH:
                continue
            if db is not None or not member.isfile() or member.size > MAX_DB:
                raise ValueError("ambiguous or invalid installed database in archive")
            db = t.extractfile(member).read()
    if db is None:
        raise ValueError("installed database missing from archive")
    return db


def check_manifest(versions, manifest):
    records = json.loads(manifest.read_text(encoding="utf-8"))["packages"]
    expected = {p["name"]: p["version"] for p in records}
    if len(expected) != len(records) or expected != versions:
        raise ValueError("manifest name/version inventory differs from actual installed database")


def solve(db, command, *, arch="aarch64"):
    versions = package_map(db)
    pkg_version = versions.get("apk-tools")
    if pkg_version is None:
        raise ValueError("apk-tools version missing from installed database")
    env = {k: v for k, v in os.environ.items() if not k.startswith("APK_")}
    env["LC_ALL"] = "C"
    ver = subprocess.run(command + ["--version"], capture_output=True, text=True, timeout=30, env=env)
    reported = re.search(r"\bapk-tools ([^,\s]+)", ver.stdout + ver.stderr)
    # apk-tools 2.x omits the Alpine revision in --version; if it is present,
    # demand the exact revision as well. Archive trust must be established separately.
    allowed = {pkg_version, re.sub(r"-r\d+$", "", pkg_version)}
    if ver.returncode or not reported or reported.group(1) not in allowed:
        raise ValueError(f"solver version must match {pkg_version}: {ver.stdout + ver.stderr}")
    print(f"Solver: {reported.group(1)}; exact installed inventory: {len(versions)} packages")
    with tempfile.TemporaryDirectory(prefix="mjarvis-closure-") as directory:
        root = Path(directory)
        installed = root / DB_PATH
        installed.parent.mkdir(parents=True)
        installed.write_bytes(db)
        config = root / "etc/apk"
        config.mkdir(parents=True)
        world, repos = config / "world", config / "repositories"
        world.write_bytes(b"")
        repos.write_bytes(b"")
        args = command + [
            "--root", str(root), "--arch", arch, "--repositories-file", str(repos),
            "--no-network", "--no-cache", "--no-scripts", "--simulate", "add",
        ] + [f"{name}={version}" for name, version in sorted(versions.items())]
        result = subprocess.run(args, capture_output=True, text=True, timeout=90, env=env, stdin=subprocess.DEVNULL)
        output = result.stdout + result.stderr
        print(output, end="" if output.endswith("\n") else "\n")
        if installed.read_bytes() != db or world.read_bytes() or repos.read_bytes():
            raise ValueError("solver changed the isolated package metadata despite simulation")
        if result.returncode or re.search(r"^ERROR:", output, re.M):
            raise ValueError("Alpine solver rejected the exact package inventory")
        count = re.search(r"^OK:.*\bin (\d+) packages\s*$", output, re.M)
        changes = re.search(r"^\s*\(\d+/\d+\)|\b(Installing|Upgrading|Downgrading|Purging|Removing|Reinstalling)\b", output, re.M)
        if not count or int(count.group(1)) != len(versions) or changes:
            raise ValueError("solver did not confirm the exact unchanged inventory")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    inputs = parser.add_mutually_exclusive_group(required=True)
    inputs.add_argument("--archive", type=Path, help="actual rootfs.tar.xz")
    inputs.add_argument("--installed-db", type=Path, help="metadata-only preflight, not an archive check")
    parser.add_argument("--sha256", help="expected actual archive SHA-256")
    parser.add_argument("--manifest", type=Path)
    parser.add_argument("apk_command", nargs=argparse.REMAINDER,
                        help="-- /absolute/path/to/verified/apk [loader arguments]")
    args = parser.parse_args()
    command = args.apk_command[1:] if args.apk_command[:1] == ["--"] else args.apk_command
    if not command:
        parser.error("provide a verified matching host apk-tools command after --")
    if args.archive and not (args.sha256 and args.manifest):
        parser.error("archive verification requires --sha256 and --manifest")
    try:
        if args.archive:
            db = archive_database(args.archive, args.sha256)
        else:
            if args.installed_db.stat().st_size > MAX_DB:
                raise ValueError("installed database exceeds size limit")
            db = args.installed_db.read_bytes()
            print("Metadata-only preflight; package payload and archive are not verified.")
        if args.manifest:
            check_manifest(package_map(db), args.manifest)
        solve(db, command)
        print("PASS: exact package dependency closure; no proposed package changes.")
    except (ValueError, OSError, KeyError, subprocess.SubprocessError, tarfile.TarError) as e:
        print(f"FAIL: {e}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
