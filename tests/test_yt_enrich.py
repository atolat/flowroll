"""Tests for pipeline/yt_enrich.py (YouTube Data API v3 enrichment).

Stdlib only, no network: the API call goes through one injectable
opener, so every test runs offline against fixture responses.
"""
import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from pipeline import yt_enrich as y


class ParseDurationTests(unittest.TestCase):
    def test_minutes_seconds(self):
        self.assertEqual(y.parse_duration("PT17M25S"), 17 * 60 + 25)

    def test_hours_minutes_seconds(self):
        self.assertEqual(y.parse_duration("PT1H2M3S"), 3600 + 123)

    def test_minutes_only(self):
        self.assertEqual(y.parse_duration("PT34M"), 34 * 60)

    def test_zero(self):
        self.assertEqual(y.parse_duration("PT0S"), 0)

    def test_invalid(self):
        for bad in (None, "", "X", "P1DT", "PT"):
            self.assertIsNone(y.parse_duration(bad), bad)


class BatchChunksTests(unittest.TestCase):
    def test_order_and_size(self):
        ids = [f"v{i:02d}" for i in range(120)]
        chunks = y.batch_chunks(ids, size=50)
        self.assertEqual([len(c) for c in chunks], [50, 50, 20])
        self.assertEqual([c[0] for c in chunks], ["v00", "v50", "v100"])
        self.assertEqual(sum(chunks, []), ids)

    def test_dedupes(self):
        self.assertEqual(y.batch_chunks(["a", "b", "a", "c"], size=50),
                         [["a", "b", "c"]])

    def test_empty(self):
        self.assertEqual(y.batch_chunks([], size=50), [])


def fixture_item(vid="aaaaaaaaaaaa", views="1234", likes="98",
                 comments="7", published="2019-03-04T12:34:56Z",
                 duration="PT17M25S", channel="Chan A",
                 status="public"):
    return {
        "id": vid,
        "statistics": {"viewCount": views, "likeCount": likes,
                       "commentCount": comments},
        "snippet": {"title": "T", "channelTitle": channel,
                    "publishedAt": published},
        "contentDetails": {"duration": duration},
        "status": {"privacyStatus": status},
    }


class ExtractItemTests(unittest.TestCase):
    def test_extracts_all_fields(self):
        row = y.extract_item(fixture_item())
        self.assertEqual(row, {
            "views": 1234, "likes": 98, "comments": 7,
            "published": "2019-03-04T12:34:56Z", "duration_s": 1045,
            "channel": "Chan A", "status": "public",
        })

    def test_missing_stats_default_zero(self):
        row = y.extract_item({"id": "bbbbbbbbbbbb"})
        self.assertEqual(row["views"], 0)
        self.assertIsNone(row["duration_s"])
        self.assertEqual(row["published"], "")


class IsFreshTests(unittest.TestCase):
    def test_none_and_empty(self):
        self.assertFalse(y.is_fresh(None))
        self.assertFalse(y.is_fresh({}))
        self.assertFalse(y.is_fresh({"fetched_utc": "not-a-date"}))

    def test_old_is_stale(self):
        doc = {"fetched_utc": "2020-01-01T00:00:00+00:00"}
        self.assertFalse(y.is_fresh(doc))

    def test_recent_is_fresh(self):
        doc = {"fetched_utc":
               "2999-01-01T00:00:00+00:00"}
        self.assertTrue(y.is_fresh(doc))


class FakeApi:
    """Injectable opener: echoes fixture items for the requested ids.

    ``fail_first_ids``: batches whose FIRST requested id is in this set
    always raise (simulating a persistent outage) — robust to retries.
    ``drop_ids``: ids the API never echoes (removed/private videos).
    """

    def __init__(self, fail_first_ids=(), drop_ids=()):
        self.fail_first_ids = set(fail_first_ids)
        self.drop_ids = set(drop_ids)
        self.calls = []

    def __call__(self, url):
        self.calls.append(url)
        ids = url.split("id=")[1].split(",")
        if ids[0] in self.fail_first_ids:
            raise RuntimeError("simulated 500")
        return {"items": [fixture_item(v) for v in ids
                          if v not in self.drop_ids]}


class FetchAllTests(unittest.TestCase):
    def test_batches_of_50_and_merge(self):
        ids = [f"v{i:02d}" for i in range(120)]
        api = FakeApi()
        by_id = y.fetch_all("K", ids, api, sleep=lambda s: None, log=lambda s: None)
        self.assertEqual(len(by_id), 120)
        self.assertEqual(len(api.calls), 3)  # 50/50/20
        self.assertIn("key=K", api.calls[0])
        self.assertEqual(by_id["v00"]["views"], 1234)

    def test_missing_ids_are_absent(self):
        api = FakeApi(drop_ids={"cccccccccccc"})
        by_id = y.fetch_all("K", ["aaaaaaaaaaaa", "bbbbbbbbbbbb", "cccccccccccc"],
                           api, sleep=lambda s: None, log=lambda s: None)
        self.assertEqual(set(by_id), {"aaaaaaaaaaaa", "bbbbbbbbbbbb"})

    def test_failed_batch_retried_then_skipped(self):
        ids = [f"v{i:02d}" for i in range(60)]
        api = FakeApi(fail_first_ids={"v00"})  # batch 1 (v00..) is down
        by_id = y.fetch_all("K", ids, api, sleep=lambda s: None,
                            log=lambda s: None)
        # batch 1 (ids 0..49) lost to the simulated outage; batch 2 kept
        self.assertEqual(set(by_id), set(ids[50:]))
        self.assertEqual(len(api.calls), 3 + 1)  # 3 retries + batch 2

    def test_recover_after_single_failure(self):
        calls = {"n": 0}

        def opener(url):
            calls["n"] += 1
            if calls["n"] == 1:
                raise RuntimeError("simulated 500")
            return {"items": [fixture_item(vid) for vid in ["a", "b"]]}

        by_id = y.fetch_all("K", ["a", "b"], opener, sleep=lambda s: None,
                            log=lambda s: None)
        self.assertEqual(set(by_id), {"a", "b"})
        self.assertEqual(calls["n"], 2)  # failed once, then succeeded


if __name__ == "__main__":
    unittest.main()
