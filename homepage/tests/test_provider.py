"""Offline checks of the optional Scholar Author integration and its public output."""
from contextlib import redirect_stdout, redirect_stderr
from io import StringIO
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch
from urllib.error import HTTPError
from urllib.parse import parse_qs, urlsplit

import update_citations as sync
from test_scholar import CLEAR, TAPE, CLUSTER


def payload():
    def entry(i, name, count):
        return {"title": name, "citation_id": sync.AUTHOR + ":" + str(i),
                "cited_by": {"value": count, "link": "https://scholar.google.com/scholar?hl=en&cites=" + CLUSTER}}
    return {"search_parameters": {"author_id": sync.AUTHOR, "engine": "google_scholar_author"},
            "author": {"name": "Yuqi Cheng"},
            "articles": [entry(1, CLEAR, 30), entry(2, TAPE, 31)]}


@patch.dict(os.environ, {"SERPAPI_KEY":"fixture-only-key!"}, clear=True)
@patch("update_citations.get_text")
class ProviderTests(TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.out = self.root / "site"
        self.page = (sync.ROOT / "index.html").read_text(encoding="utf-8")

    def test_provider_uses_scholar_author_only(self, fetch):
        fetch.return_value = json.dumps(payload())
        os.environ["GITHUB_STEP_SUMMARY"] = str(self.root / "report.md")
        sync.build(self.page, self.out)
        self.assertEqual(fetch.call_count, 1)
        url = urlsplit(fetch.call_args.args[0])
        self.assertEqual((url.scheme, url.netloc, url.path), ("https","serpapi.com","/search.json"))
        params = parse_qs(url.query)
        self.assertEqual(params["engine"], ["google_scholar_author"])
        self.assertEqual(params["author_id"], [sync.AUTHOR])
        self.assertEqual(params["api_key"], [os.environ["SERPAPI_KEY"]])
        records = json.loads((self.out / sync.STATE_NAME).read_text())["records"]
        self.assertEqual(records["clear"]["count"], 30)
        self.assertEqual(records["tape"]["count"], 31)
        self.assertEqual(records["tape"]["cluster"], CLUSTER)
        self.assertIn("Visible badges (over 30): 1.", (self.root / "report.md").read_text())
        for p in [*self.out.iterdir(), self.root / "report.md"]:
            self.assertNotIn("fixture-only-key", p.read_text())

    def test_provider_errors_retain_published_snapshot_without_key_leaks(self, fetch):
        fetch.return_value = json.dumps(payload())
        sync.build(self.page, self.out)
        previous = (self.out / sync.STATE_NAME).read_bytes()
        os.environ["GITHUB_STEP_SUMMARY"] = str(self.root / "report.md")
        cases = [HTTPError("https://example.com/?api_key=fixture-only-key!", 403,
                           "fixture-only-key denied", {}, None),
                 json.dumps({"error": "quota fixture-only-key"}), "invalid json"]
        for reply in cases:
            fetch.side_effect = [reply]
            messages = StringIO()
            with redirect_stdout(messages), redirect_stderr(messages):
                sync.build(self.page, self.out)
            self.assertIn("::warning::", messages.getvalue())
            self.assertNotIn("fixture-only-key", messages.getvalue())
            self.assertNotIn("fixture-only-key", (self.root / "report.md").read_text())
            self.assertEqual(previous, (self.out / sync.STATE_NAME).read_bytes())

    def test_reject_wrong_author_and_counts(self, fetch):
        for value in [None, True, "31", -1, 32.7]:
            data = payload()
            data["articles"][0]["cited_by"]["value"] = value
            data["articles"][1]["citation_id"] = "other:2"
            with self.assertRaises(ValueError):
                sync.parse_author_api(json.dumps(data))
        data = payload()
        data["search_parameters"]["author_id"] = "other"
        with self.assertRaises(ValueError):
            sync.parse_author_api(json.dumps(data))
        data = payload()
        data["author"]["name"] = "Other Author"
        with self.assertRaises(ValueError):
            sync.parse_author_api(json.dumps(data))

    def test_saved_counts_mode_never_calls_provider(self, fetch):
        sync.build(self.page, self.out, cached_only=True)
        fetch.assert_not_called()

    def test_source_diagnostics_do_not_expose_key(self, fetch):
        os.environ.pop("SERPAPI_KEY")
        for name, path in [("robots","/robots.txt"), ("profile","/citations")]:
            fail = HTTPError("https://example.org", 403, "Forbidden", {}, None)
            fetch.side_effect = ([fail] if name == "robots" else
                                 ["User-agent: *\nAllow: /citations?user=\n", fail])
            messages = StringIO()
            with redirect_stdout(messages), redirect_stderr(messages):
                sync.build(self.page, self.out)
            self.assertIn(path + ": HTTP 403", messages.getvalue())
        fetch.side_effect = [HTTPError("https://example.org",403,"Forbidden",{},None)]
        with self.assertRaisesRegex(ValueError, r"Pages /scholar-citations.json returned HTTP 403"):
            sync.build(self.page, self.out, base="https://example.org")
