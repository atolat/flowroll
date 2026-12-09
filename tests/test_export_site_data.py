"""Tests for pipeline/export_site_data.py (build-time web/ data export).

Stdlib only, no network, small synthetic fixtures — nothing from the real
data dir. Covers: labels.jsonl tolerance of partial lines, row merging
(dead rule, sort order, thumbnails), site.json payload shape, and the
graph.json delegation to pipeline/graph.py.
"""
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from pipeline import export_site_data as ex
from pipeline import graph as gmod

RANKED_VIDEOS = [
    {'video_id': 'aaaaaaaaaaaa', 'score': 12.0, 'n_recommender_posts': 5,
     'n_months': 3, 'sample_titles': ['t1', 't2', 't3']},
    {'video_id': 'bbbbbbbbbbbb', 'score': 9.0, 'n_recommender_posts': 3,
     'n_months': 2, 'sample_titles': []},
    {'video_id': 'cccccccccccc', 'score': 7.0, 'n_recommender_posts': 2,
     'n_months': 1, 'sample_titles': ['x']},
    {'video_id': 'dddddddddddd', 'score': 20.0, 'n_recommender_posts': 9,
     'n_months': 5, 'sample_titles': []},            # dead via meta flag
    {'video_id': 'eeeeeeeeeeee', 'score': 15.0, 'n_recommender_posts': 6,
     'n_months': 4, 'sample_titles': []},            # dead: missing title
    {'video_id': 'ffffffffffff', 'score': 4.0, 'n_recommender_posts': 1,
     'n_months': 1, 'sample_titles': []},            # no label row
]
META = {
    'aaaaaaaaaaaa': {'title': 'Armbar from closed guard', 'channel': 'Chan A',
                     'dead': False},
    'bbbbbbbbbbbb': {'title': 'Mount escape drill', 'channel': 'Chan B',
                     'dead': False},
    'cccccccccccc': {'title': 'Side control press', 'channel': 'Chan C',
                     'dead': False},
    'dddddddddddd': {'title': 'Dead flagged', 'channel': 'Chan D',
                     'dead': True},
    'eeeeeeeeeeee': {'title': '', 'channel': '', 'dead': False},
    'ffffffffffff': {'title': 'Unlabeled video', 'channel': 'Chan F',
                     'dead': False},
}
LABELS = {
    'aaaaaaaaaaaa': {'kind': 'technique', 'positions': ['closed-guard'],
                     'techniques': ['armbar'], 'needs_manual': False,
                     'sentiment': 'positive', 'gi': 'gi'},
    'bbbbbbbbbbbb': {'kind': 'drill', 'positions': ['mount'],
                     'techniques': ['mount-escape'], 'needs_manual': True,
                     'sentiment': 'negative', 'gi': 'nogi'},
    'cccccccccccc': {'kind': 'technique', 'positions': ['side-control'],
                     'techniques': ['armbar'], 'needs_manual': False,
                     'sentiment': 'neutral', 'gi': 'both'},
    'dddddddddddd': {'kind': 'match', 'positions': [], 'techniques': [],
                     'needs_manual': False},
    'eeeeeeeeeeee': {'kind': 'news', 'positions': [], 'techniques': [],
                     'needs_manual': False},
}
# YouTube Data API v3 enrichment (yt_stats.json) — only some videos present
YT_STATS = {
    'fetched_utc': '2026-12-07T00:00:00+00:00',
    'n': 2,
    'by_id': {
        'aaaaaaaaaaaa': {'views': 1000000, 'likes': 12000,
                         'comments': 300,
                         'published': '2019-03-04T12:34:56Z',
                         'duration_s': 1045, 'channel': 'Chan A',
                         'status': 'public'},
        'cccccccccccc': {'views': 50000, 'likes': 800, 'comments': 12,
                         'published': '2021-01-01T00:00:00Z',
                         'duration_s': 755, 'channel': 'Chan C',
                         'status': 'public'},
    },
}
# labels.jsonl text: complete lines + a truncated final line + a blank line
LABELS_TEXT = "\n".join(
    json.dumps({**row, "video_id": vid}) for vid, row in LABELS.items()) + \
    "\n" + '{"kind": "technique", "video_id": "ZZZZZZZZZZZ", "pos\n' + "\n"


class Fixture:
    """Writes the three data files into a fresh temp dir."""

    def __init__(self, with_yt=True):
        self.dir = Path(tempfile.mkdtemp(prefix="flowroll-export-test-"))
        self.out = self.dir / "out"
        self.data = self.dir / "data"
        self.data.mkdir()
        (self.data / "ranked.json").write_text(json.dumps(
            {'generated_utc': '2026-12-06T00:00:00Z',
             'n_videos': len(RANKED_VIDEOS), 'videos': RANKED_VIDEOS}))
        (self.data / "videos_meta.json").write_text(json.dumps(META))
        (self.data / "labels.jsonl").write_text(LABELS_TEXT)
        if with_yt:
            (self.data / "yt_stats.json").write_text(json.dumps(YT_STATS))

    def teardown(self):
        import shutil
        shutil.rmtree(self.dir, ignore_errors=True)


class LoadLabelsTests(unittest.TestCase):
    def test_skips_partial_and_blank_lines(self):
        fx = Fixture()
        self.addCleanup(fx.teardown)
        labels = ex.load_labels(str(fx.data / "labels.jsonl"))
        self.assertEqual(set(labels), set(LABELS))  # no ZZZZ row, no crash

    def test_missing_file_returns_empty(self):
        self.assertEqual(ex.load_labels("/nonexistent/labels.jsonl"), {})


class MergeVideosTests(unittest.TestCase):
    def setUp(self):
        self.videos, self.ok, self.dead = ex.merge_videos(
            RANKED_VIDEOS, META, LABELS)

    def test_sorted_by_score_dead_last(self):
        self.assertEqual([v['video_id'] for v in self.videos],
                         ['aaaaaaaaaaaa', 'bbbbbbbbbbbb', 'cccccccccccc',
                          'ffffffffffff', 'dddddddddddd', 'eeeeeeeeeeee'])

    def test_dead_rule_and_flags(self):
        by_id = {v['video_id']: v for v in self.videos}
        self.assertTrue(by_id['dddddddddddd']['dead'])   # meta flag
        self.assertTrue(by_id['eeeeeeeeeeee']['dead'])   # missing title
        self.assertFalse(by_id['aaaaaaaaaaaa']['dead'])

    def test_thumb_url_live_vs_dead(self):
        by_id = {v['video_id']: v for v in self.videos}
        self.assertEqual(by_id['aaaaaaaaaaaa']['thumb'],
                         'https://i.ytimg.com/vi/aaaaaaaaaaaa/mqdefault.jpg')
        self.assertEqual(by_id['dddddddddddd']['thumb'], '')

    def test_label_merge_and_missing_label(self):
        by_id = {v['video_id']: v for v in self.videos}
        self.assertEqual(by_id['aaaaaaaaaaaa']['kind'], 'technique')
        self.assertEqual(by_id['aaaaaaaaaaaa']['positions'], ['closed-guard'])
        self.assertEqual(by_id['aaaaaaaaaaaa']['techniques'], ['armbar'])
        self.assertTrue(by_id['bbbbbbbbbbbb']['needs_manual'])
        self.assertEqual(by_id['ffffffffffff']['kind'], 'unknown')
        self.assertEqual(by_id['ffffffffffff']['positions'], [])

    def test_resolved_counts(self):
        self.assertEqual((self.ok, self.dead), (5, 1))

    def test_sentiment_merged_and_default_none(self):
        by_id = {v['video_id']: v for v in self.videos}
        self.assertEqual(by_id['aaaaaaaaaaaa']['sentiment'], 'positive')
        self.assertEqual(by_id['bbbbbbbbbbbb']['sentiment'], 'negative')
        self.assertEqual(by_id['cccccccccccc']['sentiment'], 'neutral')
        # dddd/eeee labels carry no sentiment key -> None, never a guess
        self.assertIsNone(by_id['dddddddddddd']['sentiment'])
        # no label row at all -> None
        self.assertIsNone(by_id['ffffffffffff']['sentiment'])

    def test_gi_merged_and_default_unknown(self):
        by_id = {v['video_id']: v for v in self.videos}
        self.assertEqual(by_id['aaaaaaaaaaaa']['gi'], 'gi')
        self.assertEqual(by_id['bbbbbbbbbbbb']['gi'], 'nogi')
        self.assertEqual(by_id['cccccccccccc']['gi'], 'both')
        # no gi key in the label -> "unknown" (not stated), never a guess
        self.assertEqual(by_id['dddddddddddd']['gi'], 'unknown')
        # no label row at all -> "unknown"
        self.assertEqual(by_id['ffffffffffff']['gi'], 'unknown')


class HmsTests(unittest.TestCase):
    def test_with_hours(self):
        self.assertEqual(ex.hms(3723), "1:02:03")

    def test_minutes_only(self):
        self.assertEqual(ex.hms(1045), "17:25")

    def test_passthrough(self):
        self.assertIsNone(ex.hms(None))
        self.assertIsNone(ex.hms("PT17M25S"))


class TreeTests(unittest.TestCase):
    def setUp(self):
        self.videos, _, _ = ex.merge_videos(RANKED_VIDEOS, META, LABELS)
        self.tree = ex.build_tree(self.videos)
        self.by_id = {t["id"]: t for t in self.tree}

    def test_sections_and_counts(self):
        self.assertEqual([t["id"] for t in self.tree],
                         ["mat", "match", "news", "community"])
        # 3 live main-kind rows; dddd/eeee are dead; ffff is unlabeled
        self.assertEqual(self.by_id["mat"]["count"], 3)
        self.assertEqual(self.by_id["match"]["count"], 0)
        self.assertEqual(self.by_id["news"]["count"], 0)
        self.assertEqual(self.by_id["community"]["count"], 0)

    def test_only_mat_has_positions(self):
        self.assertFalse(self.by_id["match"]["positions"])
        self.assertEqual(self.by_id["match"]["positions"], [])
        self.assertEqual(self.by_id["news"]["positions"], [])
        self.assertEqual(self.by_id["community"]["positions"], [])

    def test_positions_in_vocabulary_order(self):
        ids = [p["id"] for p in self.by_id["mat"]["positions"]]
        order = list(gmod.POSITIONS)
        self.assertEqual(ids, [p for p in order if p in ids])
        self.assertEqual(ids, ["closed-guard", "mount", "side-control"])

    def test_position_counts_and_top_techniques(self):
        closed = self.by_id["mat"]["positions"][0]
        self.assertEqual(closed["id"], "closed-guard")
        self.assertEqual(closed["label"], "closed guard")
        self.assertEqual(closed["count"], 1)
        self.assertEqual(closed["techniques"],
                         [{"id": "armbar", "label": "armbar", "count": 1}])

    def test_max_techniques_cap(self):
        vids = [{"dead": False, "kind": "technique",
                 "positions": ["closed-guard"],
                 "techniques": [f"tech-{i}"]} for i in range(20)]
        tree = ex.build_tree(vids, max_techniques=12)
        self.assertEqual(len(tree[0]["positions"][0]["techniques"]), 12)

    def test_dead_rows_excluded_from_counts(self):
        vids = [{"dead": True, "kind": "technique",
                 "positions": ["closed-guard"], "techniques": ["armbar"]}]
        tree = ex.build_tree(vids)
        self.assertEqual(tree[0]["count"], 0)
        self.assertEqual(tree[0]["positions"], [])


class YtMergeTests(unittest.TestCase):
    def test_yt_fields_merged_and_null_when_absent(self):
        yt = YT_STATS["by_id"]
        videos, _, _ = ex.merge_videos(RANKED_VIDEOS, META, LABELS, yt)
        by_id = {v['video_id']: v for v in videos}
        a = by_id['aaaaaaaaaaaa']
        self.assertEqual(a['views'], 1000000)
        self.assertEqual(a['likes'], 12000)
        self.assertEqual(a['published'], '2019-03-04T12:34:56Z')
        self.assertEqual(a['duration_s'], 1045)
        self.assertEqual(a['duration_hms'], '17:25')
        # no yt_stats row -> all nulls, row still present
        b = by_id['bbbbbbbbbbbb']
        self.assertIsNone(b['views'])
        self.assertIsNone(b['likes'])
        self.assertIsNone(b['published'])
        self.assertIsNone(b['duration_hms'])

    def test_merge_without_yt_arg(self):
        videos, _, _ = ex.merge_videos(RANKED_VIDEOS, META, LABELS)
        self.assertTrue(all(v['views'] is None for v in videos))


class MainTests(unittest.TestCase):
    def test_main_writes_site_and_graph_json(self):
        fx = Fixture()
        self.addCleanup(fx.teardown)
        rc = ex.main(['--data', str(fx.data), '--out', str(fx.out)])
        self.assertEqual(rc, 0)
        site = json.loads((fx.out / "site.json").read_text())
        graph = json.loads((fx.out / "graph.json").read_text())

        self.assertEqual(site['n_videos'], 6)
        self.assertEqual(site['positions'], list(gmod.POSITIONS))
        self.assertEqual(len(site['positions']), 27)
        self.assertEqual(site['resolved'], 5)
        self.assertEqual(site['unresolved'], 1)
        self.assertEqual([v['video_id'] for v in site['videos'][:2]],
                         ['aaaaaaaaaaaa', 'bbbbbbbbbbbb'])
        # gi rides on every row (labeler field; unknown when not stated)
        by_id = {v['video_id']: v for v in site['videos']}
        self.assertEqual(by_id['aaaaaaaaaaaa']['gi'], 'gi')
        self.assertEqual(by_id['bbbbbbbbbbbb']['gi'], 'nogi')
        self.assertEqual(by_id['cccccccccccc']['gi'], 'both')
        self.assertEqual(by_id['ffffffffffff']['gi'], 'unknown')

        # kind sections + navigation tree in the payload
        self.assertEqual(site['sections'], ex.SECTIONS)
        tree = {t['id']: t for t in site['tree']}
        self.assertEqual(tree['mat']['count'], 3)
        self.assertEqual([p['id'] for p in tree['mat']['positions']],
                         ['closed-guard', 'mount', 'side-control'])
        self.assertEqual(tree['match']['positions'], [])

        # graph.json must be exactly what pipeline/graph.py builds
        self.assertEqual(graph, gmod.build_graph(LABELS, RANKED_VIDEOS, META))

        # dead videos never contribute to the graph
        self.assertEqual(graph['n_videos'], 3)
        node_ids = {n['id'] for n in graph['nodes']}
        self.assertIn('closed-guard', node_ids)
        self.assertIn('side-control', node_ids)
        self.assertIn('armbar', node_ids)           # 2 videos -> node
        self.assertNotIn('mount-escape', node_ids)  # 1 video -> below cutoff
        edge_pairs = {(e['source'], e['target']) for e in graph['edges']}
        self.assertEqual(edge_pairs, {('closed-guard', 'armbar'),
                                      ('side-control', 'armbar')})
        self.assertTrue(all(e['weight'] == 1 for e in graph['edges']))

    def test_main_publishes_yt_signals(self):
        fx = Fixture()
        self.addCleanup(fx.teardown)
        rc = ex.main(['--data', str(fx.data), '--out', str(fx.out)])
        self.assertEqual(rc, 0)
        site = json.loads((fx.out / "site.json").read_text())
        self.assertEqual(site['yt_fetched_utc'], YT_STATS['fetched_utc'])
        by_id = {v['video_id']: v for v in site['videos']}
        self.assertEqual(by_id['aaaaaaaaaaaa']['views'], 1000000)
        self.assertEqual(by_id['cccccccccccc']['duration_hms'], '12:35')
        self.assertIsNone(by_id['dddddddddddd']['views'])

    def test_main_without_yt_stats(self):
        fx = Fixture(with_yt=False)
        self.addCleanup(fx.teardown)
        rc = ex.main(['--data', str(fx.data), '--out', str(fx.out)])
        self.assertEqual(rc, 0)
        site = json.loads((fx.out / "site.json").read_text())
        self.assertIsNone(site['yt_fetched_utc'])
        self.assertTrue(all(v['views'] is None for v in site['videos']))

    def test_main_reads_flowroll_data_env(self):
        fx = Fixture()
        self.addCleanup(fx.teardown)
        old = os.environ.get('FLOWROLL_DATA')
        os.environ['FLOWROLL_DATA'] = str(fx.data)
        try:
            rc = ex.main(['--out', str(fx.out)])
        finally:
            if old is None:
                os.environ.pop('FLOWROLL_DATA', None)
            else:
                os.environ['FLOWROLL_DATA'] = old
        self.assertEqual(rc, 0)
        self.assertTrue((fx.out / "site.json").exists())
        self.assertTrue((fx.out / "graph.json").exists())


if __name__ == "__main__":
    unittest.main()
