"""Offline fixtures only. Citation data here is synthetic."""
import unittest
from lxml import html
import json

from update_citations import build_snapshot, parse_profile, render_page, robots_allowed


PROFILE = "JPFlY-UAAAAJ"
DAY = "2026-01-02"
CLEAR = "A synthetic clear title"
TAPE = "A synthetic tape title"
CLUSTER = "9876543210123456789"
PAGE = f"""<!doctype html>
<div id="papers">
  <article id="clear"><h3><a>{CLEAR}</a></h3></article>
  <article id="tape"><h3><a>{TAPE}</a></h3></article>
</div>
<script id="scholar-data" type="application/json">{{}}</script>"""


def embedded_records(page):
    blocks = html.fromstring(page).xpath('//script[@id="scholar-data" and @type="application/json"]')
    if len(blocks) != 1:
        raise AssertionError("Expected one citation data block.")
    return json.loads(blocks[0].text)


def row(key, title, count, cluster=None):
    link = f'/citations?user={PROFILE}&amp;citation_for_view={PROFILE}:{key}'
    cited = f' href="/scholar?cites={cluster}"' if cluster else ""
    return (f'<tr class="gsc_a_tr"><td class="gsc_a_t">'
            f'<a class="gsc_a_at" href="{link}">{title}</a></td>'
            f'<td class="gsc_a_c"><a class="gsc_a_ac gs_ibl"{cited}>{count}</a></td></tr>')


def profile(*rows):
    return '<div id="gsc_prf_in">Yuqi Cheng</div><table>' + ''.join(rows) + '</table>'


class ProfileTests(unittest.TestCase):
    def test_specific_allow(self):
        policy = 'User-agent: *\nDisallow: /citations?\nAllow: /citations?user=\n'
        self.assertTrue(robots_allowed(policy))

    def test_fail_closed(self):
        for policy in ('', '<html>Unavailable</html>', 'User-agent: *\nDisallow: /',
                       'User-agent: YuqiAcademicHomepage\nDisallow: /citations'):
            with self.subTest(policy=policy):
                self.assertFalse(robots_allowed(policy))

    def test_title_order_and_unknown_counts(self):
        markup = profile(row('first', 'Paper A &amp; B', 31, CLUSTER),
                         row('second', 'Pending', ''),
                         row('third', 'Paper C', 30, '12345'))
        self.assertEqual(parse_profile(markup),
                         [('Paper A & B', 31, CLUSTER), ('Paper C', 30, '12345')])

    def test_reject_invalid_profiles(self):
        good = profile(row('first', 'Paper A', 31, CLUSTER))
        for markup in ('', '<html>Access denied</html>', profile(),
                       good.replace('Yuqi Cheng', 'Other Researcher'),
                       good.replace(PROFILE, 'OtherIdAAAAJ')):
            with self.subTest(markup=markup):
                with self.assertRaises(ValueError):
                    parse_profile(markup)


class SnapshotTests(unittest.TestCase):
    def test_threshold_and_partial_update(self):
        old = {'count': 52, 'cluster': '142', 'updated': '2026-01-01'}
        previous = {'tape': old, 'clear': dict(old, count=45, cluster=CLUSTER)}
        result = build_snapshot(PAGE, [(CLEAR, 30, CLUSTER)], previous, DAY)
        self.assertEqual(result['clear'], {'count': 30, 'cluster': CLUSTER, 'updated': DAY})
        self.assertEqual(result['tape'], old)

    def test_render_snapshot(self):
        rows = [(TAPE, 37, CLUSTER), (CLEAR, 31, None)]
        result = build_snapshot(PAGE, rows, {}, DAY)
        self.assertEqual(result['clear']['count'], 31)
        self.assertEqual(result['tape']['count'], 37)
        rendered = render_page(PAGE, result)
        self.assertEqual(embedded_records(rendered), result)

    def test_missing_or_repeated_data_slot_is_rejected(self):
        for page in (PAGE.split("<script")[0], PAGE + PAGE):
            with self.subTest(page=page), self.assertRaises(ValueError):
                render_page(page, {})

    def test_invalid_record_cannot_be_injected(self):
        with self.assertRaises(ValueError):
            render_page(PAGE, {"clear": {"count": 85, "updated": DAY, "cluster": "</script>"}})

    def test_unrelated_profile_cannot_overwrite_cache(self):
        previous = {'clear': {'count': 31, 'cluster': CLUSTER, 'updated': '2026-01-01'}}
        with self.assertRaises(ValueError):
            build_snapshot(PAGE, [('Unrelated publication', 300, '777')], previous, DAY)


if __name__ == '__main__':
    unittest.main()
