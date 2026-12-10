import json
from pathlib import Path
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from pipeline import transcribe as T


def _write(data, name, obj):
    if isinstance(obj, list):  # JSONL (one row per line)
        (data / name).write_text('\n'.join(json.dumps(r) for r in obj) + '\n',
                                 encoding='utf-8')
    else:                       # single JSON object
        (data / name).write_text(json.dumps(obj), encoding='utf-8')


class TranscribeFixtures:
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.data = Path(self.tmp.name)
        # ranked order: b, a, c, d
        _write(self.data, 'ranked.json', {
            'generated_utc': '2026-01-01T00:00:00Z', 'n_videos': 4,
            'videos': [
                {'video_id': 'bbbbbbbbbbb', 'score': 9, 'sample_titles': []},
                {'video_id': 'aaaaaaaaaaa', 'score': 8, 'sample_titles': []},
                {'video_id': 'ccccccccccc', 'score': 7, 'sample_titles': []},
                {'video_id': 'ddddddddddd', 'score': 6, 'sample_titles': []},
            ]})
        # curation: a+b learnable, c match, d uncurated
        _write(self.data, 'curation.jsonl', [
            {'video_id': 'aaaaaaaaaaa', 'usefulness': 'learnable',
             'relevant': True, 'domain': 'bjj'},
            {'video_id': 'bbbbbbbbbbb', 'usefulness': 'learnable',
             'relevant': True, 'domain': 'bjj'},
            {'video_id': 'ccccccccccc', 'usefulness': 'match_footage',
             'relevant': True, 'domain': 'bjj'},
        ])
        # meta: c is dead (irrelevant, not learnable anyway); d live but uncurated
        _write(self.data, 'videos_meta.json', {
            'aaaaaaaaaaa': {'title': 'A', 'dead': False},
            'bbbbbbbbbbb': {'title': 'B', 'dead': False},
            'ccccccccccc': {'title': 'C', 'dead': True},
            'ddddddddddd': {'title': 'D', 'dead': False},
        })
        # yt_stats: a+b+c have duration_s; d missing (drops from pool)
        _write(self.data, 'yt_stats.json', {
            'fetched_utc': '2026-01-01T00:00:00Z', 'n': 3, 'by_id': {
                'aaaaaaaaaaa': {'duration_s': 60, 'status': 'public'},
                'bbbbbbbbbbb': {'duration_s': 300, 'status': 'public'},
                'ccccccccccc': {'duration_s': 120, 'status': 'public'},
            }})

    def tearDown(self):
        self.tmp.cleanup()


class PoolTests(TranscribeFixtures, unittest.TestCase):
    def test_pool_is_learnable_live_ordered_by_rank(self):
        pool = T.learnable_pool(self.data)
        self.assertEqual(pool, [('bbbbbbbbbbb', 300), ('aaaaaaaaaaa', 60)])

    def test_pending_skips_existing_and_respects_only_and_limit(self):
        pool = T.learnable_pool(self.data)
        self.assertEqual(
            [v for v, _ in T.pending(pool, {}, set(), limit=1)],
            ['bbbbbbbbbbb'])
        self.assertEqual(
            [v for v, _ in T.pending(pool, {'bbbbbbbbbbb': {}}, set())],
            ['aaaaaaaaaaa'])
        self.assertEqual(
            [v for v, _ in T.pending(pool, {}, set(), only={'aaaaaaaaaaa'})],
            ['aaaaaaaaaaa'])
        with self.assertRaises(ValueError):
            T.pending(pool, {}, set(), only={'zzzzzzzzzzz'})

    def test_pending_excludes_permanently_skipped_ids(self):
        pool = T.learnable_pool(self.data)
        # a is transcribed, b is permanently skipped -> only b excluded by
        # skip, a excluded by existing; nothing left
        self.assertEqual(
            T.pending(pool, {'aaaaaaaaaaa': {}}, {'bbbbbbbbbbb'}), [])
        # skipping a (no transcript) leaves only b
        self.assertEqual(
            [v for v, _ in T.pending(pool, {}, {'aaaaaaaaaaa'})],
            ['bbbbbbbbbbb'])


class PermanentTests(unittest.TestCase):
    def test_is_permanent_markers(self):
        self.assertTrue(T.is_permanent('ERROR: Video unavailable'))
        self.assertTrue(T.is_permanent('Private video. Sign in to confirm.'))
        self.assertTrue(T.is_permanent('age-restriction; sign in to confirm'))
        self.assertTrue(T.is_permanent('RuntimeError: no decodable audio stream'))
        # transient: retried, not marked done
        self.assertFalse(T.is_permanent('HTTP Error 403: Forbidden'))
        self.assertFalse(T.is_permanent('HTTP Error 429: Too Many Requests'))
        self.assertFalse(T.is_permanent('yt-dlp exit 1'))
        self.assertFalse(T.is_permanent(''))


class FormatTests(unittest.TestCase):
    def test_fmt_ts(self):
        self.assertEqual(T.fmt_ts(0), '00:00')
        self.assertEqual(T.fmt_ts(61), '01:01')
        self.assertEqual(T.fmt_ts(3661), '1:01:01')
        self.assertEqual(T.fmt_ts(59.6), '01:00')

    def test_transcript_row_contract(self):
        words = [{'start': 0.5, 'end': 0.9, 'text': 'the'},
                 {'start': 0.9, 'end': 1.4, 'text': 'armbar'}]
        row = T.transcript_row('aaaaaaaaaaa', 'large-v3-turbo', 60, words,
                               'the armbar', 'en', 14.0)
        self.assertEqual(row['video_id'], 'aaaaaaaaaaa')
        self.assertEqual(row['n_words'], 2)
        self.assertEqual(row['n_words'], len(row['words']))
        self.assertAlmostEqual(row['rt'], 14.0 / 60.0, places=3)
        self.assertEqual(row['source'], 'whisper')
        self.assertEqual(row['words'][0], {'start': 0.5, 'end': 0.9,
                                           'text': 'the'})

    def test_transcript_row_rejects_malformed_words(self):
        good = [{'start': 0.0, 'end': 0.5, 'text': 'x'}]
        for bad in ([{'start': 0.0, 'end': 0.5}],       # missing text
                    [{'start': '0', 'end': 0.5, 'text': 'x'}],  # str start
                    [{'start': 0.0, 'end': 0.5, 'text': 'x',
                      'extra': 1}]):                     # extra key
            with self.assertRaises(ValueError):
                T.transcript_row('aaaaaaaaaaa', 'large-v3-turbo', 60, bad,
                                 'x', 'en', 1.0)
        self.assertIsNotNone(T.transcript_row('aaaaaaaaaaa', 'large-v3-turbo',
                                              60, good, 'x', 'en', 1.0))


if __name__ == '__main__':
    unittest.main()
