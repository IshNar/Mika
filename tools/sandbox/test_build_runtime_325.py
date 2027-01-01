# SPDX-License-Identifier: Apache-2.0
import importlib.util
import os
from pathlib import Path
import tarfile
import tempfile
import unittest

SPEC = importlib.util.spec_from_file_location("candidate", Path(__file__).with_name("build-runtime-325.py"))
candidate = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(candidate)


class CandidateBuildTest(unittest.TestCase):
    def test_pinned_input_rejects_change(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "pinned"
            p.write_bytes(b"original")
            sha = candidate.digest(p.read_bytes())
            self.assertEqual(candidate.pinned(p, sha), b"original")
            p.write_bytes(b"changed")
            with self.assertRaisesRegex(RuntimeError, "SHA-256 mismatch"):
                candidate.pinned(p, sha)

    def test_archive_is_stable_across_mtimes_and_creation_order(self):
        with tempfile.TemporaryDirectory() as d:
            d = Path(d)
            archives = []
            for i in (0, 1):
                root = d / f"root{i}"
                root.mkdir()
                names = ("z", "a") if i else ("a", "z")
                for n in names:
                    (root / n).write_bytes(n.encode())
                    os.utime(root / n, (123+i, 123+i))
                (root / "dir").mkdir()
                (root / "dir" / "link").symlink_to("../a")
                os.link(root / "a", root / "a-hardlink")
                out = d / f"{i}.tar.xz"
                self.assertEqual(candidate.archive(root, out, 1), (3, 5))
                with tarfile.open(out) as t:
                    members = t.getmembers()
                    self.assertEqual({m.name for m in members}, {"a", "z", "a-hardlink", "dir", "dir/link"})
                    self.assertEqual(t.getmember("dir/link").linkname, "../a")
                    self.assertTrue(t.getmember("a-hardlink").isreg())
                    self.assertTrue(all(m.mtime == 1 and m.uid == m.gid == 0 for m in members))
                archives.append(out.read_bytes())
            self.assertEqual(*archives)

    def test_archive_rejects_special_file(self):
        with tempfile.TemporaryDirectory() as d:
            d = Path(d)
            root = d / "root"
            root.mkdir()
            os.mkfifo(root / "fifo")
            with self.assertRaisesRegex(RuntimeError, "unexpected special entry"):
                candidate.archive(root, d / "bad.tar.xz", 1)


if __name__ == "__main__":
    unittest.main()
