"""Offline checks for a blocked citation refresh during a normal page edit."""
from contextlib import redirect_stderr, redirect_stdout
from io import StringIO
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch
from urllib.error import HTTPError

import update_citations as sync
from test_scholar import PAGE, CLEAR


SITE = "https://example.org"
RULES = "User-agent: *\nAllow: /citations?user=\n"
RECORDS = {
    "clear": {"count": 42, "cluster": "1234567890123456789", "updated": "2025-03-11"},
    "tape": {"count": 30, "cluster": None, "updated": "2025-04-08"},
}


@patch.dict(os.environ, {}, clear=True)
@patch("update_citations.get_text")
class RefreshTests(TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.out = Path(temp.name)
        self.page = PAGE
        self.state = json.dumps({"author": sync.AUTHOR, "titles": sync.papers(self.page),
                                 "records": RECORDS})

    def check_output(self, out, expected):
        state = json.loads((out / sync.STATE_NAME).read_text(encoding="utf-8"))
        self.assertEqual(state["records"], expected)
        page = (out / "index.html").read_text(encoding="utf-8")
        self.assertEqual(page, sync.render_page(self.page, expected))

    def test_scholar_outage_publishes_new_content_with_original_dates(self, fetch):
        for endpoint in ("robots", "profile"):
            for code in (403, 429, "timeout"):
                with self.subTest(endpoint=endpoint, code=code):
                    out = self.out / f"{endpoint}-{code}"
                    url = sync.ORIGIN + ("/robots.txt" if endpoint == "robots" else sync.ROUTE)
                    error = (TimeoutError("offline") if code == "timeout"
                             else HTTPError(url, code, "Access denied", {}, None))
                    fetch.side_effect = [self.state] + ([RULES] if endpoint == "profile" else []) + [error]
                    messages = StringIO()
                    with redirect_stdout(messages), redirect_stderr(messages):
                        sync.build(self.page, out, base=SITE)
                    self.assertRegex(messages.getvalue(), r"(?i)warn|cache|saved|retai|skip|previous|fallback")
                    self.check_output(out, RECORDS)

    def test_no_counts_invented_on_a_blocked_first_refresh(self, fetch):
        fetch.side_effect = [HTTPError(SITE + "/" + sync.STATE_NAME, 404, "New site", {}, None),
                             RULES, HTTPError(sync.ORIGIN + sync.ROUTE, 403, "Forbidden", {}, None)]
        sync.build(self.page, self.out, base=SITE)
        self.check_output(self.out, {})

    def test_unreadable_hosted_snapshot_must_not_be_replaced(self, fetch):
        prior = {"index.html": "Previously published page", sync.STATE_NAME: self.state}
        for name, data in prior.items():
            (self.out / name).write_text(data, encoding="utf-8")
        fetch.side_effect = HTTPError(SITE + "/" + sync.STATE_NAME, 403, "Forbidden", {}, None)
        with self.assertRaises(Exception):
            sync.build(self.page, self.out, base=SITE)
        self.assertEqual(fetch.call_count, 1)
        for name, data in prior.items():
            self.assertEqual((self.out / name).read_text(encoding="utf-8"), data)

    def test_cached_only_reads_hosted_snapshot_without_requesting_scholar(self, fetch):
        fetch.return_value = self.state
        sync.build(self.page, self.out, base=SITE, cached_only=True)
        self.assertEqual(fetch.call_count, 1)
        self.assertEqual(fetch.call_args.args[0], SITE + "/" + sync.STATE_NAME)
        self.check_output(self.out, RECORDS)

    def test_reused_id_with_new_title_drops_previous_count(self, fetch):
        fetch.return_value = self.state
        self.page = self.page.replace(CLEAR, "A different paper")
        sync.build(self.page, self.out, base=SITE, cached_only=True)
        self.check_output(self.out, {"tape": RECORDS["tape"]})

    def test_malformed_snapshot_cannot_clear_existing_counts(self, fetch):
        fetch.return_value = json.dumps({"author": sync.AUTHOR, "titles": {}, "records": []})
        with self.assertRaisesRegex(ValueError, "incomplete"):
            sync.build(self.page, self.out, base=SITE, cached_only=True)
        self.assertFalse((self.out / sync.STATE_NAME).exists())
