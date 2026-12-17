"""Offline fixtures only. Citation data here is synthetic."""
import unittest
from pathlib import Path

from update_citations import build_snapshot, parse_profile, render_page, robots_allowed


PROFILE = "JPFlY-UAAAAJ"
DAY = "2026-01-02"
CLEAR = "Self-supervised contrastive learning for integrative single cell RNA-seq data analysis"
TAPE = "Deep autoencoder for interpretable tissue-adaptive deconvolution and cell-type-specific gene analysis"
CLUSTER = "9876543210123456789"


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
    @classmethod
    def setUpClass(cls):
        cls.page = (Path(__file__).resolve().parents[1] / 'index.html').read_text(encoding='utf-8')

    def test_threshold_and_partial_update(self):
        old = {'count': 52, 'cluster': '142', 'updated': '2026-01-01'}
        previous = {'tape': old, 'clear': dict(old, count=45, cluster=CLUSTER)}
        result = build_snapshot(self.page, [(CLEAR, 30, CLUSTER)], previous, DAY)
        self.assertEqual(result['clear'], {'count': 30, 'cluster': CLUSTER, 'updated': DAY})
        self.assertEqual(result['tape'], old)

    def test_render_snapshot(self):
        rows = [(TAPE, 37, CLUSTER), (CLEAR, 31, None)]
        result = build_snapshot(self.page, rows, {}, DAY)
        self.assertEqual(result['clear']['count'], 31)
        self.assertEqual(result['tape']['count'], 37)
        rendered = render_page(self.page, result)
        for value in (CLUSTER, DAY, '31', '37'):
            self.assertIn(value, rendered)

    def test_unrelated_profile_cannot_overwrite_cache(self):
        previous = {'clear': {'count': 31, 'cluster': CLUSTER, 'updated': '2026-01-01'}}
        with self.assertRaises(ValueError):
            build_snapshot(self.page, [('Unrelated publication', 300, '777')], previous, DAY)


if __name__ == '__main__':
    unittest.main()
