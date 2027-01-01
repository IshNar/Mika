import hashlib
import importlib.util
import io
import json
from pathlib import Path
import subprocess
import tarfile
import tempfile
import unittest
from unittest.mock import patch

SCRIPT = Path(__file__).with_name("check-runtime-closure.py")
spec = importlib.util.spec_from_file_location("check_runtime_closure", SCRIPT)
gate = importlib.util.module_from_spec(spec)
spec.loader.exec_module(gate)

DB = b"P:apk-tools\nV:3.0.15-r0\nA:aarch64\n\nP:toy\nV:2.0-r1\nA:noarch\n\n"


class ClosureCheckTest(unittest.TestCase):
    def test_map_rejects_duplicates_wrong_arch_and_flag_names(self):
        self.assertEqual({"apk-tools": "3.0.15-r0", "toy": "2.0-r1"}, gate.package_map(DB))
        for db in [DB + DB, DB.replace(b"noarch", b"x86_64"), DB.replace(b"P:toy", b"P:--force")]:
            with self.assertRaises(ValueError):
                gate.package_map(db)

    def test_archive_hash_and_manifest_match(self):
        with tempfile.TemporaryDirectory() as d:
            archive = Path(d) / "rootfs.tar.xz"
            with tarfile.open(archive, "w:xz") as t:
                info = tarfile.TarInfo(gate.DB_PATH)
                info.size = len(DB)
                t.addfile(info, io.BytesIO(DB))
            sha = hashlib.sha256(archive.read_bytes()).hexdigest()
            self.assertEqual(DB, gate.archive_database(archive, sha))
            with self.assertRaisesRegex(ValueError, "SHA-256"):
                gate.archive_database(archive, "0" * 64)
            manifest = Path(d) / "packages.json"
            v = gate.package_map(DB)
            manifest.write_text(json.dumps({"packages": [{"name": n, "version": x} for n, x in v.items()]}))
            gate.check_manifest(v, manifest)
            manifest.write_text('{"packages":[]}')
            with self.assertRaisesRegex(ValueError, "inventory differs"):
                gate.check_manifest(v, manifest)

    def simulated(self, output, *, code=0, version="3.0.15-r0", edit=False):
        def run(args, **kwargs):
            if args[-1] == "--version":
                return subprocess.CompletedProcess(args, 0, f"apk-tools {version}, compiled for x86_64.\n", "")
            root = Path(args[args.index("--root") + 1])
            repos = Path(args[args.index("--repositories-file") + 1])
            self.assertTrue({"--no-network", "--no-cache", "--no-scripts", "--simulate"}.issubset(args))
            self.assertEqual(args[-2:], ["apk-tools=3.0.15-r0", "toy=2.0-r1"])
            self.assertEqual(DB, (root / gate.DB_PATH).read_bytes())
            self.assertEqual(b"", repos.read_bytes())
            if edit:
                (root / "etc/apk/world").write_text("unexpected")
            return subprocess.CompletedProcess(args, code, output, "")
        return patch.object(gate.subprocess, "run", side_effect=run)

    def test_exact_success(self):
        with self.simulated("OK: 2 B in 2 packages\n"):
            gate.solve(DB, ["/verified/apk"])

    def test_rejected_solver_errors_count_and_transaction(self):
        for out, code in [
            ("ERROR: unable to select packages\n", 1),
            ("ERROR: failed to read repositories\nOK: 2 B in 2 packages\n", 0),
            ("OK: 1 B in 1 packages\n", 0),
            ("(1/1) Upgrading toy\nOK: 2 B in 2 packages\n", 0),
        ]:
            with self.subTest(out=out), self.simulated(out, code=code), self.assertRaises(ValueError):
                gate.solve(DB, ["/verified/apk"])

    def test_mismatched_solver_version_is_rejected(self):
        with self.simulated("", version="3.0.12-r0"), self.assertRaisesRegex(ValueError, "version must match"):
            gate.solve(DB, ["/verified/apk"])

    def test_unexpected_metadata_write_is_rejected(self):
        with self.simulated("OK: 2 B in 2 packages\n", edit=True), self.assertRaisesRegex(ValueError, "changed"):
            gate.solve(DB, ["/verified/apk"])


if __name__ == "__main__":
    unittest.main()
