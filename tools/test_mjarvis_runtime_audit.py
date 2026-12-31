import unittest

from mjarvis_runtime_audit import package_queries, pypi_queries, summarize


class RuntimeAuditTest(unittest.TestCase):
    def test_groups_subpackages_by_origin_and_version(self):
        grouped, queries = package_queries({
            "alpine": "3.22.8",
            "packages": [
                {"name": "libcrypto3", "origin": "openssl", "version": "3.5.10-r0"},
                {"name": "libssl3", "origin": "openssl", "version": "3.5.10-r0"},
            ],
        })
        self.assertEqual(len(queries), 1)
        self.assertEqual(queries[0]["package"], {"ecosystem": "Alpine:v3.22", "name": "openssl"})
        self.assertEqual(grouped[("openssl", "3.5.10-r0")], {"libcrypto3", "libssl3"})

    def test_pypi_queries_normalize_names_and_deduplicate(self):
        grouped, queries = pypi_queries({
            "spec": "mika.pip-requires/v1",
            "wheels": [
                {"pkg": "Example_Pkg", "version": "1.0", "filename": "a.whl"},
                {"pkg": "example-pkg", "version": "1.0", "filename": "b.whl"},
            ],
        })
        self.assertEqual(queries, [{"package": {"ecosystem": "PyPI", "name": "example-pkg"}, "version": "1.0"}])
        self.assertEqual(grouped[("example-pkg", "1.0")], {"a.whl", "b.whl"})

    def test_empty_or_wrong_pypi_lock_fails(self):
        for lock in ({"spec": "mika.pip-requires/v1", "wheels": []}, {"spec": "other", "wheels": []}):
            with self.assertRaises(ValueError):
                pypi_queries(lock)

    def test_vulnerability_ids_are_deduplicated(self):
        result = summarize(
            {("openssl", "3.5.9-r0"): {"libssl3"}},
            {"results": [{"vulns": [{"id": "CVE-example"}, {"id": "CVE-example"}]}]},
        )
        self.assertEqual(result, [("openssl", "3.5.9-r0", ["CVE-example"])])

    def test_incomplete_response_does_not_pass(self):
        grouped = {("openssl", "3.5.9-r0"): {"libssl3"}}
        with self.assertRaises(ValueError):
            summarize(grouped, {"results": []})
        with self.assertRaises(ValueError):
            summarize(grouped, {"results": [{"next_page_token": "more"}]})


if __name__ == "__main__":
    unittest.main()
