import importlib.util
from pathlib import Path
import tempfile
import unittest
from urllib.error import HTTPError, URLError

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("upstreams", ROOT / "scripts/check_upstreams.py")
upstreams = importlib.util.module_from_spec(spec)
spec.loader.exec_module(upstreams)


class UpstreamTests(unittest.TestCase):
    def source(self, pin=None):
        return {"directory": "a__b", "repository": "a/b", "declared_license": "MIT", "mirrored_commit": pin}

    def fetch(self, url):
        if "/commits?" in url:
            return [{"sha": "a" * 40}]
        return {"license": {"spdx_id": "MIT"}, "archived": False,
                "html_url": "https://github.com/a/b", "stargazers_count": 1}

    def test_unpinned_snapshot_never_claims_current(self):
        result = upstreams.inspect_source(self.source(), {}, self.fetch)
        self.assertEqual(result["flags"], ["snapshot-unpinned"])

    def test_detects_head_change_and_snapshot_drift(self):
        previous = {"a__b": {"head_sha": "b" * 40}}
        result = upstreams.inspect_source(self.source("b" * 40), previous, self.fetch)
        self.assertIn("head-changed-since-check", result["flags"])
        self.assertIn("snapshot-behind-head", result["flags"])

    def test_license_archival_and_missing_license_are_visible(self):
        def fetch(url):
            data = self.fetch(url)
            if isinstance(data, dict):
                data.update(license=None, archived=True)
            return data
        flags = upstreams.inspect_source(self.source(), {}, fetch)["flags"]
        self.assertIn("license-needs-review", flags)
        self.assertIn("archived", flags)

    def test_fetch_failure_is_not_success_and_does_not_leak_error_body(self):
        def fail(url):
            raise URLError("secret response")
        result = upstreams.inspect_source(self.source(), {}, fail)
        self.assertEqual(result["status"], "error")
        self.assertNotIn("secret", str(result))

    def test_discovers_only_declared_mirrors(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "skills/a__b/SOURCE.md"
            path.parent.mkdir(parents=True)
            path.write_text("- 原始仓库: https://github.com/a/b\n- License: MIT\n", encoding="utf-8")
            sources = upstreams.discover_sources(Path(temp))
            self.assertEqual(sources[0]["repository"], "a/b")
            self.assertIsNone(sources[0]["mirrored_commit"])

    def test_partial_failure_preserves_baseline_until_recovery(self):
        def fail(url):
            raise URLError("offline")
        old = {"a__b": {"head_sha": "b" * 40}}
        failed = upstreams.inspect_source(self.source(), old, fail)
        self.assertEqual(failed["last_success_head_sha"], "b" * 40)
        recovered = upstreams.inspect_source(self.source(), {"a__b": failed}, self.fetch)
        self.assertIn("head-changed-since-check", recovered["flags"])

    def http_404(self, url):
        raise HTTPError(url, 404, "Not Found", None, None)

    def gone_source(self):
        return dict(self.source(), known_gone=True, gone_since="2026-12-07")

    def test_known_gone_404_is_reported_separately_not_as_error(self):
        result = upstreams.inspect_source(self.gone_source(), {}, self.http_404)
        self.assertEqual(result["status"], "gone")
        self.assertEqual(result["flags"], ["upstream-gone"])
        self.assertEqual(result["http_status"], 404)
        self.assertEqual(result["gone_since"], "2026-12-07")

    def test_unmarked_404_is_still_an_error(self):
        result = upstreams.inspect_source(self.source(), {}, self.http_404)
        self.assertEqual(result["status"], "error")
        self.assertEqual(result["http_status"], 404)

    def test_known_gone_source_that_answers_is_flagged_for_review(self):
        result = upstreams.inspect_source(self.gone_source(), {}, self.fetch)
        self.assertEqual(result["status"], "ok")
        self.assertIn("upstream-recovered", result["flags"])

    def test_discovers_gone_marker_and_exit_code_ignores_it(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "skills/a__b/SOURCE.md"
            path.parent.mkdir(parents=True)
            path.write_text("- 原始仓库: https://github.com/a/b\n- License: MIT\n"
                            "- 上游状态: gone (HTTP 404 since 2026-12-07)\n", encoding="utf-8")
            source = upstreams.discover_sources(Path(temp))[0]
        self.assertTrue(source["known_gone"])
        self.assertEqual(source["gone_since"], "2026-12-07")
        gone_report = {"sources": [upstreams.inspect_source(source, {}, self.http_404)],
                       "akshare": {"status": "ok", "version": "1.20.77"}}
        error_report = {"sources": [upstreams.inspect_source(self.source(), {}, self.http_404)],
                        "akshare": {"status": "ok", "version": "1.20.77"}}
        self.assertEqual(upstreams.exit_code(gone_report), 0)
        self.assertEqual(upstreams.exit_code(error_report), 1)

    def test_markdown_groups_gone_sources_out_of_the_main_table(self):
        gone_source = dict(self.gone_source(), directory="gone__x")
        error_source = dict(self.source(), directory="err__y")
        report = {"checked_at_utc": "2026-12-12T00:00:00+00:00",
                  "sources": [upstreams.inspect_source(gone_source, {}, self.http_404),
                              upstreams.inspect_source(error_source, {}, self.http_404)],
                  "akshare": {"status": "ok", "version": "1.20.77"}}
        text = upstreams.markdown(report)
        main_table = text.split("## 已知失效源")[0]
        self.assertIn("## 已知失效源 / Known gone upstreams", text)
        self.assertIn("`gone__x` | [a/b]", text)
        self.assertIn("`err__y`", main_table)
        self.assertNotIn("`gone__x`", main_table)


if __name__ == "__main__":
    unittest.main()
