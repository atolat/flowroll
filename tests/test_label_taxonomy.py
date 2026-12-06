from contextlib import redirect_stdout
import io
import json
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import Mock, patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from pipeline import label_taxonomy as labeler

GOOD = dict(kind='technique', positions=['closed-guard'], actions=['submission'],
            techniques=['Arm Bar', 'Juji Gatame'], level='unknown', gi='both',
            sentiment='neutral', confidence=0.8)
IDS = ['abcdefghijk', '12345678901']


class TaxonomyTests(unittest.TestCase):
    def setUp(self):
        self.enterContext(redirect_stdout(io.StringIO()))

    def test_rate_limit_waits_two_seconds_after_last_response(self):
        model = labeler.LocalModel()
        response = Mock()
        response.read.return_value = '{"choices":[{"message":{"content":"{}"}}]}'
        response_context = self.enterContext(patch.object(model.opener, 'open'))
        response_context.return_value.__enter__.return_value = response
        with patch.object(labeler.time, 'monotonic', side_effect=[10, 10.5, 13]), \
                patch.object(labeler.time, 'sleep') as sleep:
            self.assertEqual(model('example 1'), '{}')
            self.assertEqual(model('example 2'), '{}')
            sleep.assert_called_once_with(1.5)

    def test_valid_row_accepts_multiple_controlled_labels(self):
        row = dict(GOOD, positions=['closed-guard', 'mount', 'mount'])
        self.assertEqual(labeler.validate(row)['positions'], ['closed-guard', 'mount'])

    def test_validator_rejects_bad_vocab_schema_and_confidence(self):
        for changes in ({'kind': 'tutorial'}, {'positions': ['front-headlock']},
                        {'actions': ['submit']}, {'gi': 'yes'}, {'confidence': True},
                        {'confidence': float('nan')}, {'confidence': 1.1},
                        {'techniques': 'armbar'}, {'extra': 1}):
            with self.subTest(changes=changes), self.assertRaises(ValueError):
                labeler.validate(dict(GOOD, **changes))

    def test_parser_reads_fences_and_stray_text(self):
        payload = json.dumps(GOOD)
        for text in (payload, f'```json\n{payload}\n```', f'Here is {{not JSON}}: {payload}\nDone.'):
            with self.subTest(text=text):
                self.assertEqual(labeler.parse(text), GOOD)

    def test_parser_rejects_duplicate_keys_and_multiple_objects(self):
        for payload in ('{"kind":"match","kind":"news"}', '{} {}', '[{}]'):
            with self.subTest(payload=payload), self.assertRaises(ValueError):
                labeler.parse(payload)

    def test_action_suffixes_strip_to_known_base_move(self):
        names = {'armbar': 'armbar', 'ankle-lock': 'ankle-lock-unspecified',
                 'heel-hook': 'heel-hook'}
        techs, unknown = labeler.canonicalize(
            ['armbar-escape', 'Ankle Lock Defense', 'heel-hook-grip-break',
             'mystery-escape'], names)
        self.assertEqual(techs, ['armbar', 'ankle-lock-unspecified', 'heel-hook'])
        self.assertTrue(unknown)  # mystery-escape has no known base

    def test_suffix_strip_never_publishes_unreviewed_base(self):
        names = {'kimura': 'kimura'}
        techs, unknown = labeler.canonicalize(['kimura-counter', 'brand-new-move'], names)
        self.assertEqual(techs, ['kimura'])
        self.assertTrue(unknown)

    def test_names_allow_self_map_canonicals_but_no_chains(self):
        names = labeler.load_names(ROOT / 'site/taxonomy/names.json')
        self.assertGreaterEqual(len(names), 50)
        for alias, canonical in names.items():
            self.assertEqual(alias, labeler.name_key(alias))
            self.assertEqual(canonical, labeler.name_key(canonical))
            # A self-map declares a canonical with no aliases yet; a mapping to
            # a key is only a chain when that key maps somewhere else.
            if alias != canonical and names.get(canonical) not in (None, canonical):
                self.fail(f'chain detected at {alias}')
        self.assertEqual(labeler.canonicalize(GOOD['techniques'], names), (['armbar'], False))
        self.assertEqual(labeler.canonicalize(['rnc', ' APOST TITLE '], names), (['rnc'], True))

    def test_retry_after_invalid_output(self):
        model = Mock(side_effect=['not JSON', json.dumps(GOOD)])
        row, raw = labeler.label_video(IDS[0], '{}', model, {'arm-bar': 'armbar', 'juji-gatame': 'armbar'})
        self.assertEqual(model.call_count, 2)
        self.assertFalse(row['needs_manual'])
        self.assertEqual(row['techniques'], ['armbar'])
        self.assertIsNone(raw)

    def test_final_retry_uses_error_and_safe_fallback(self):
        malformed = json.dumps(dict(GOOD, kind='surfing', positions=['mount', 'this-is-not-bjj']))
        model = Mock(side_effect=['not JSON', malformed, malformed])
        row, raw = labeler.label_video(IDS[0], '{}', model, {})
        self.assertEqual(model.call_count, 3)
        self.assertIn('kind must be', model.call_args.args[0])
        self.assertEqual(row['kind'], 'other')
        self.assertEqual(row['positions'], ['mount'])
        self.assertTrue(row['needs_manual'])
        self.assertNotIn('raw', row)
        self.assertEqual(raw, malformed)

    def test_resume_append_and_selective_replacement(self):
        with tempfile.TemporaryDirectory() as directory:
            data = Path(directory)
            (data / 'ranked.json').write_text(json.dumps({'videos': [{'video_id': vid} for vid in IDS]}))
            (data / 'mentions.jsonl').write_text(json.dumps({'video_id': IDS[1], 'post_title': 'PRIVATE_TITLE'}) + '\n')
            (data / 'videos_meta.json').write_text('{}')
            labels = data / 'labels.jsonl'
            previous = json.dumps({'video_id': IDS[0], 'kind': 'match'}) + '\n'
            labels.write_text(previous)
            model = Mock(return_value=json.dumps(dict(GOOD, techniques=[])))
            with patch.dict(os.environ, {'FLOWROLL_DATA': directory}):
                labeler.run(data, {}, model, limit=1)
                model.assert_not_called()
                labeler.run(data, {}, model)
                self.assertEqual(model.call_count, 1)
                self.assertIn('PRIVATE_TITLE', model.call_args.args[0])
                self.assertTrue(labels.read_text().startswith(previous))
                self.assertNotIn('PRIVATE_TITLE', labels.read_text())
                labeler.run(data, {}, model, only={IDS[0]})
                self.assertEqual(model.call_count, 2)
                rows = list(map(json.loads, labels.read_text().splitlines()))
                self.assertEqual([row['video_id'] for row in rows], IDS)
                self.assertEqual([row['kind'] for row in rows], ['technique', 'technique'])

    def test_raw_failure_is_private(self):
        with tempfile.TemporaryDirectory() as directory:
            data = Path(directory)
            (data / 'ranked.json').write_text(json.dumps({'videos': [{'video_id': IDS[0]}]}))
            (data / 'mentions.jsonl').write_text('')
            (data / 'videos_meta.json').write_text('{}')
            labeler.run(data, {}, Mock(return_value='PRIVATE_TITLE'))
            public = json.loads((data / 'labels.jsonl').read_text())
            private = data / 'labels.manual.private.jsonl'
            self.assertTrue(public['needs_manual'])
            self.assertNotIn('PRIVATE_TITLE', json.dumps(public))
            self.assertEqual(json.loads(private.read_text())['raw'], 'PRIVATE_TITLE')
            self.assertEqual(private.stat().st_mode & 0o777, 0o600)


if __name__ == '__main__':
    unittest.main()
