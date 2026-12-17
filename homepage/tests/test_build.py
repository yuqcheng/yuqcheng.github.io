"""Exercise publication, partial updates and failures without making network requests."""
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch
import json

import update_citations as sync
from test_scholar import CLEAR, TAPE, CLUSTER, profile, row

RULES = """User-agent: *
Disallow: /scholar
Disallow: /citations?
Allow: /citations?user=
Disallow: /citations?*cstart=
Disallow: /citations?user=*%40
Disallow: /citations?user=*@
"""


class BuildTests(TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.out = Path(tmp.name)
        self.page = (sync.ROOT / "index.html").read_text(encoding="utf-8")

    @patch("update_citations.get_text")
    def test_incremental_publish(self, download):
        first = profile(row('a', CLEAR, 31, CLUSTER), row('b', TAPE, '1,123', '99'))
        download.side_effect = [RULES, first]
        sync.build(self.page, self.out)
        self.assertEqual([c.args[0] for c in download.call_args_list],
                         [sync.ORIGIN + "/robots.txt", sync.ORIGIN + sync.ROUTE])
        state = (self.out / sync.STATE_NAME).read_text()
        self.assertEqual(json.loads(state)['records']['tape']['count'], 1123)
        download.side_effect = [state, RULES, profile(row('a', CLEAR, 30, CLUSTER))]
        sync.build(self.page, self.out, "https://example.com/")
        new = json.loads((self.out / sync.STATE_NAME).read_text())['records']
        self.assertEqual((new['clear']['count'], new['tape']['count']), (30,1123))
        live = (self.out / 'index.html').read_text()
        self.assertEqual(json.loads(live.split(sync.START)[1].split(sync.END)[0]), new)
        download.side_effect = [RULES, '<html>verification required</html>']
        with self.assertRaises(ValueError):
            sync.build(self.page, self.out)
        self.assertEqual(live, (self.out / 'index.html').read_text())
        download.side_effect = [RULES, TimeoutError('offline')]
        with self.assertRaises(TimeoutError):
            sync.build(self.page, self.out)
        self.assertEqual(live, (self.out / 'index.html').read_text())

    @patch("update_citations.get_text")
    def test_policy_or_ambiguity_stops_publication(self, download):
        download.return_value = "User-agent: *\nDisallow: /"
        with self.assertRaises(ValueError):
            sync.build(self.page, self.out)
        self.assertEqual(download.call_count, 1)
        download.side_effect = [RULES, profile(row('a', CLEAR, 200), row('b', CLEAR, 222))]
        with self.assertRaises(ValueError):
            sync.build(self.page, self.out)
        self.assertFalse((self.out / 'index.html').exists())

    @patch("update_citations.get_text")
    def test_local_build_never_fetches(self, download):
        sync.build(self.page, self.out, cached_only=True)
        download.assert_not_called()
        self.assertEqual(self.page, (self.out / 'index.html').read_text())
