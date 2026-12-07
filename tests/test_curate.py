from contextlib import redirect_stdout
import io
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import Mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from pipeline import curate as curator
from pipeline import export_site_data as exporter
from pipeline import graph as graph_mod

GOOD = dict(relevant=True, domain='bjj', usefulness='learnable',
            reason='armbar tutorial', confidence=0.9)
IDS = ['abcdefghijk', '12345678901']


class CurationTests(unittest.TestCase):
    def setUp(self):
        self.enterContext(redirect_stdout(io.StringIO()))

    def test_validator_rejects_bad_vocab_schema_and_confidence(self):
        for changes in ({'relevant': 'yes'}, {'domain': 'surfing'},
                        {'usefulness': 'tutorial'}, {'reason': 5},
                        {'confidence': 1.1}, {'confidence': True},
                        {'confidence': float('nan')}, {'extra': 1}):
            with self.subTest(changes=changes), self.assertRaises(ValueError):
                curator.validate(dict(GOOD, **changes))
        self.assertEqual(curator.validate(GOOD)['domain'], 'bjj')

    def test_off_topic_and_mma_are_excluded_domains(self):
        self.assertEqual(set(curator.EXCLUDED_DOMAINS), {'off_topic', 'mma'})
        self.assertTrue(curator.excluded_domain('off_topic'))
        self.assertTrue(curator.excluded_domain('mma'))
        self.assertFalse(curator.excluded_domain('bjj'))
        self.assertFalse(curator.excluded_domain('judo_wrestling'))

    def test_salvage_keeps_typed_parts_and_defaults_visible(self):
        safe = curator.salvage({'domain': 'mma', 'confidence': 'high'})
        self.assertEqual(safe['domain'], 'mma')  # in-vocab: model saw MMA
        self.assertTrue(safe['relevant'])  # typed default: keep
        self.assertEqual(safe['usefulness'], 'none')
        self.assertEqual(safe['confidence'], 0.0)

    def test_curation_excluded_and_uncurated_kept(self):
        curation = {
            'aaaaaaaaaaa': {'relevant': True, 'domain': 'bjj'},
            'bbbbbbbbbbb': {'relevant': True, 'domain': 'judo_wrestling'},
            'ccccccccccc': {'relevant': False, 'domain': 'mma'},
            'ddddddddddd': {'relevant': True, 'domain': 'off_topic'},
        }
        self.assertFalse(curator.curation_excluded(curation, 'aaaaaaaaaaa'))
        self.assertFalse(curator.curation_excluded(curation, 'bbbbbbbbbbb'))
        self.assertTrue(curator.curation_excluded(curation, 'ccccccccccc'))
        self.assertTrue(curator.curation_excluded(curation, 'ddddddddddd'))
        # An in-flight pass must not delete content: uncurated stays listed.
        self.assertFalse(curator.curation_excluded(curation, 'eeeeeeeeeee'))

    def test_filtered_ranked_drops_only_curation_excluded(self):
        curation = {
            'aaaaaaaaaaa': {'relevant': True, 'domain': 'bjj'},
            'bbbbbbbbbbb': {'relevant': True, 'domain': 'off_topic'},
            'ccccccccccc': {'relevant': False, 'domain': 'bjj'},
        }
        ranked = [{'video_id': vid} for vid in
                  ['aaaaaaaaaaa', 'bbbbbbbbbbb', 'ccccccccccc', 'ddddddddddd']]
        kept = curator.filtered_ranked(ranked, curation)
        self.assertEqual([r['video_id'] for r in kept],
                         ['aaaaaaaaaaa', 'ddddddddddd'])
        self.assertIs(curator.filtered_ranked(ranked, None), ranked)

    def test_curate_video_retries_then_succeeds(self):
        model = Mock(side_effect=['not JSON', json.dumps(GOOD)])
        row, raw = curator.curate_video(IDS[0], '{}', model)
        self.assertEqual(model.call_count, 2)
        self.assertTrue(row['relevant'])
        self.assertIsNone(raw)
        self.assertNotIn('video_id', GOOD)
        self.assertEqual(row['video_id'], IDS[0])

    def test_curate_video_salvages_partial_and_returns_raw(self):
        bad = json.dumps({'domain': 'mma', 'confidence': 'high'})
        model = Mock(return_value=bad)
        row, raw = curator.curate_video(IDS[0], '{}', model)
        self.assertEqual(model.call_count, 3)
        self.assertEqual(row['domain'], 'mma')
        self.assertEqual(row['confidence'], 0.0)
        self.assertEqual(raw, bad)

    def test_run_resume_append_and_selective_replacement(self):
        with tempfile.TemporaryDirectory() as directory:
            data = Path(directory)
            (data / 'ranked.json').write_text(json.dumps(
                {'videos': [{'video_id': vid} for vid in IDS]}))
            (data / 'mentions.jsonl').write_text(json.dumps(
                {'video_id': IDS[1], 'post_title': 'PRIVATE_TITLE'}) + '\n')
            (data / 'videos_meta.json').write_text('{}')
            curation = data / curator.PUBLIC
            previous = json.dumps({'video_id': IDS[0], **GOOD}) + '\n'
            curation.write_text(previous)
            model = Mock(return_value=json.dumps(GOOD))
            curator.run(data, model, limit=1)
            model.assert_not_called()
            curator.run(data, model)
            self.assertEqual(model.call_count, 1)
            self.assertIn('PRIVATE_TITLE', model.call_args.args[0])
            self.assertTrue(curation.read_text().startswith(previous))
            self.assertNotIn('PRIVATE_TITLE', curation.read_text())
            curator.run(data, model, only={IDS[0]})
            self.assertEqual(model.call_count, 2)
            rows = list(map(json.loads, curation.read_text().splitlines()))
            self.assertEqual([row['video_id'] for row in rows], IDS)
            self.assertEqual(rows[0]['domain'], 'bjj')

    def test_run_rejects_unknown_only_id(self):
        with tempfile.TemporaryDirectory() as directory:
            data = Path(directory)
            (data / 'ranked.json').write_text(json.dumps(
                {'videos': [{'video_id': IDS[0]}]}))
            (data / 'mentions.jsonl').write_text('')
            (data / 'videos_meta.json').write_text('{}')
            with self.assertRaises(ValueError):
                curator.run(data, Mock(), only={'zzz_not_in_ranked'})

    def test_raw_failure_is_private(self):
        with tempfile.TemporaryDirectory() as directory:
            data = Path(directory)
            (data / 'ranked.json').write_text(json.dumps(
                {'videos': [{'video_id': IDS[0]}]}))
            (data / 'mentions.jsonl').write_text('')
            (data / 'videos_meta.json').write_text('{}')
            curator.run(data, Mock(return_value='PRIVATE_TITLE'))
            public = json.loads((data / curator.PUBLIC).read_text())
            self.assertTrue(public['relevant'])  # salvage default: keep
            self.assertNotIn('PRIVATE_TITLE', json.dumps(public))
            private = data / 'curation.manual.private.jsonl'
            self.assertEqual(json.loads(private.read_text())['raw'],
                             'PRIVATE_TITLE')
            self.assertEqual(private.stat().st_mode & 0o777, 0o600)


class ExportCurationTests(unittest.TestCase):
    def setUp(self):
        self.rank = {}
        self.meta = {}
        self.labels = {}
        for vid, kind in (('aaaaaaaaaaa', 'technique'), ('bbbbbbbbbbb', 'match'),
                          ('ccccccccccc', 'news'), ('ddddddddddd', 'technique')):
            self.rank[vid] = {'video_id': vid, 'score': 9}
            self.meta[vid] = {'title': f'title for {vid}', 'channel': 'chan'}
            self.labels[vid] = {'kind': kind}
        self.rank['aaaaaaaaaaa'].update(
            {'positions': ['mount'], 'techniques': ['armbar']})
        self.ranked_doc = {'generated_utc': '2026-12-07', 'n_videos': 4,
                           'videos': [self.rank[v] for v in self.rank]}
        self.curation = {
            'bbbbbbbbbbb': {'relevant': False, 'domain': 'mma'},
            'ccccccccccc': {'relevant': True, 'domain': 'bjj'},
            'ddddddddddd': {'relevant': True, 'domain': 'off_topic'},
        }

    def test_export_drops_curation_excluded_videos(self):
        labels = {v: dict(self.labels[v]) for v in self.labels}
        payload = exporter.build_site_payload(self.ranked_doc, self.meta,
                                              labels, curation=self.curation)
        self.assertEqual([v['video_id'] for v in payload['videos']],
                         ['aaaaaaaaaaa', 'ccccccccccc'])
        self.assertEqual(payload['n_videos'], 2)
        self.assertEqual(payload['n_total_recommended'], 4)
        self.assertEqual(payload['n_curation_excluded'], 2)
        mat = next(s for s in payload['tree'] if s['id'] == 'mat')
        self.assertEqual(mat['count'], 1)
        match = next(s for s in payload['tree'] if s['id'] == 'match')
        self.assertEqual(match['count'], 0)

    def test_export_without_curation_is_unchanged(self):
        labels = {v: dict(self.labels[v]) for v in self.labels}
        payload = exporter.build_site_payload(self.ranked_doc, self.meta, labels)
        self.assertEqual(payload['n_videos'], 4)
        self.assertEqual(payload['n_total_recommended'], 4)
        self.assertEqual(payload['n_curation_excluded'], 0)
        self.assertEqual(len(payload['videos']), 4)

    def test_graph_omits_curation_dropped_videos(self):
        labels = {'aaaaaaaaaaa': {'kind': 'technique', 'positions': ['mount'],
                                  'techniques': ['armbar']},
                  'bbbbbbbbbbb': {'kind': 'technique', 'positions': ['mount'],
                                  'techniques': ['armbar']}}
        ranked = [self.rank['aaaaaaaaaaa'], self.rank['bbbbbbbbbbb']]
        full = graph_mod.build_graph(labels, ranked, self.meta)
        self.assertIn('bbbbbbbbbbb', json.dumps(full))
        filtered = curator.filtered_ranked(ranked, self.curation)
        graph = graph_mod.build_graph(labels, filtered, self.meta)
        dumped = json.dumps(graph)
        self.assertIn('aaaaaaaaaaa', dumped)
        self.assertNotIn('bbbbbbbbbbb', dumped)
        self.assertEqual(graph['n_videos'], 1)


if __name__ == '__main__':
    unittest.main()
