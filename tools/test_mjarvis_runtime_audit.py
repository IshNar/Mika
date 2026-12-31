import unittest

from mjarvis_runtime_audit import package_queries, summarize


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
