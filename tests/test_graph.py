"""Tests for the v1 co-occurrence graph (pipeline/graph.py, docs §4) and the
data export's tolerance of a partially rewritten labels.jsonl. Stdlib only,
no network, small synthetic fixtures — nothing from the real data dir.
"""
import importlib.util
import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from pipeline import graph as g

RANKED = [
    {'video_id': 'vid000000001', 'score': 10.0},
    {'video_id': 'vid000000002', 'score': 8.0},
    {'video_id': 'vid000000003', 'score': 6.0},
    {'video_id': 'vid000000004', 'score': 4.0},
    {'video_id': 'vid000000005', 'score': 9.0},  # dead video
    {'video_id': 'vid000000006', 'score': 7.0},
    {'video_id': 'vid000000007', 'score': 3.0},  # no label row
    {'video_id': 'vid000000008', 'score': 2.0},  # sub-threshold technique
]
LABELS = {
    'vid000000001': {'kind': 'technique', 'positions': ['mount', 'side-control'],
                     'techniques': ['armbar', 'kimura']},
    'vid000000002': {'kind': 'technique', 'positions': ['mount'],
                     'techniques': ['armbar']},
    'vid000000003': {'kind': 'technique', 'positions': ['closed-guard'],
                     'techniques': ['triangle']},
    'vid000000004': {'kind': 'technique', 'positions': ['closed-guard'],
                     'techniques': ['triangle']},
    'vid000000005': {'kind': 'technique', 'positions': ['mount'],
                     'techniques': ['armbar', 'kimura']},
    'vid000000006': {'kind': 'technique', 'positions': ['half-guard'],
                     'techniques': ['kimura']},
    'vid000000008': {'kind': 'technique', 'positions': ['closed-guard'],
                     'techniques': ['omoplata']},
}
META = {f'vid00000000{i}': {'title': f'title {i}', 'dead': False} for i in range(1, 9)}
META['vid000000005'] = {'title': 'dead link', 'dead': True}


def _nodes(graph):
    return {n['id']: n for n in graph['nodes']}


def _edges(graph):
    return {(e['source'], e['target']): e['weight'] for e in graph['edges']}


def _load_export():
    """Load pipeline/export_site_data.py (replaced site/build.py)."""
    spec = importlib.util.spec_from_file_location(
        'flowroll_export', ROOT / 'pipeline' / 'export_site_data.py')
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class GraphTests(unittest.TestCase):
    def test_positions_single_class_with_counts(self):
        self.assertEqual(len(g.POSITIONS), 27)
        graph = g.build_graph(LABELS, RANKED, META)
        nodes = _nodes(graph)
        for p in ('mount', 'side-control', 'closed-guard', 'half-guard'):
            self.assertEqual(nodes[p]['type'], 'position', p)
        self.assertEqual(nodes['mount']['count'], 2)
        self.assertEqual(nodes['side-control']['count'], 1)
        self.assertEqual(nodes['closed-guard']['count'], 3)
        self.assertEqual(nodes['half-guard']['count'], 1)

    def test_technique_nodes_require_min_videos(self):
        graph = g.build_graph(LABELS, RANKED, META)
        nodes = _nodes(graph)
        self.assertEqual(nodes['armbar']['type'], 'technique')
        self.assertEqual(nodes['armbar']['count'], 2)
        self.assertNotIn('omoplata', nodes)  # only 1 video -> not a node
        strict = g.build_graph(LABELS, RANKED, META, min_technique_videos=3)
        self.assertFalse(any(n['id'] == 'armbar' for n in strict['nodes']))
        self.assertEqual(strict['min_technique_videos'], 3)

    def test_dead_videos_excluded_from_nodes_and_videos(self):
        graph = g.build_graph(LABELS, RANKED, META)
        nodes = _nodes(graph)
        # vid5 is dead: without exclusion mount/armbar/kimura would each be 3
        self.assertEqual(nodes['mount']['count'], 2)
        self.assertEqual(nodes['armbar']['count'], 2)
        self.assertEqual(nodes['kimura']['count'], 2)
        self.assertEqual(nodes['mount']['videos'], ['vid000000001', 'vid000000002'])
        self.assertEqual(graph['n_videos'], 6)
        # no resolved title = dead, same rule as the list
        meta2 = dict(META, **{'vid000000002': {'title': '', 'dead': False}})
        nodes2 = _nodes(g.build_graph(LABELS, RANKED, meta2))
        self.assertEqual(nodes2['mount']['count'], 1)
        self.assertNotIn('armbar', nodes2)  # drops to 1 video -> below threshold

    def test_edge_weights_and_dropped_edges_to_non_nodes(self):
        graph = g.build_graph(LABELS, RANKED, META)
        edges = _edges(graph)
        self.assertEqual(edges[('mount', 'armbar')], 2)      # vid1 + vid2
        self.assertEqual(edges[('mount', 'kimura')], 1)      # vid1 only (vid5 dead)
        self.assertEqual(edges[('side-control', 'armbar')], 1)
        self.assertEqual(edges[('side-control', 'kimura')], 1)
        self.assertEqual(edges[('closed-guard', 'triangle')], 2)
        self.assertEqual(edges[('half-guard', 'kimura')], 1)
        self.assertEqual(len(edges), 6)
        self.assertNotIn(('closed-guard', 'omoplata'), edges)  # omoplata not a node

    def test_top_videos_ordered_by_score_and_capped(self):
        graph = g.build_graph(LABELS, RANKED, META, max_node_videos=2)
        nodes = _nodes(graph)
        # closed-guard videos by score: vid3 (6.0), vid4 (4.0), vid8 (2.0)
        self.assertEqual(nodes['closed-guard']['videos'], ['vid000000003', 'vid000000004'])
        default = g.build_graph(LABELS, RANKED, META)
        self.assertEqual(_nodes(default)['closed-guard']['videos'],
                         ['vid000000003', 'vid000000004', 'vid000000008'])

    def test_duplicate_labels_counted_once_per_video(self):
        labels = {
            'vid000000001': {'kind': 'technique',
                             'positions': ['mount', 'mount'],
                             'techniques': ['armbar', 'armbar', 'kimura']},
            'vid000000002': {'kind': 'technique', 'positions': ['mount'],
                             'techniques': ['armbar', 'kimura']},
        }
        graph = g.build_graph(labels, RANKED[:2], META)
        nodes = _nodes(graph)
        self.assertEqual(nodes['mount']['count'], 2)
        self.assertEqual(nodes['armbar']['count'], 2)   # not 4 (duplicates in vid1)
        self.assertEqual(nodes['kimura']['count'], 2)
        self.assertEqual(_edges(graph)[('mount', 'armbar')], 2)  # not 3

    def test_unlabeled_and_unranked_videos_ignored(self):
        graph = g.build_graph(LABELS, RANKED, META)
        json.dumps(graph)  # JSON-serializable (embedded verbatim in the page)
        self.assertFalse(any(n['id'] == 'turtle' for n in graph['nodes']))
        labels = dict(LABELS, vidzzzzzzzz9={'kind': 'technique', 'positions': ['turtle'],
                                            'techniques': ['x-lock']})
        graph2 = g.build_graph(labels, RANKED, META)
        self.assertFalse(any(n['id'] == 'turtle' for n in graph2['nodes']))
        self.assertNotIn('vid000000007', [v for n in graph['nodes'] for v in n['videos']])


class BuildLabelLoadingTests(unittest.TestCase):
    def test_load_labels_tolerates_truncated_last_line(self):
        export = _load_export()
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'labels.jsonl'
            path.write_text(
                json.dumps({'video_id': 'aaaaaaaaaaa', 'kind': 'technique',
                            'positions': ['mount'], 'techniques': ['armbar']}) + '\n' +
                json.dumps({'video_id': 'bbbbbbbbbbb', 'kind': 'match'}) + '\n' +
                '{"video_id": "ccccccccc", "ki')  # cut off mid-write by the labeler
            labels = export.load_labels(str(path))
            self.assertEqual(set(labels), {'aaaaaaaaaaa', 'bbbbbbbbbbb'})

    def test_load_labels_missing_file(self):
        export = _load_export()
        path = str(Path(tempfile.gettempdir()) / 'does-not-exist-labels.jsonl')
        self.assertEqual(export.load_labels(path), {})


if __name__ == '__main__':
    unittest.main()
