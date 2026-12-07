#!/usr/bin/env python3
"""YouTube Data API v3 enrichment: views, likes, publish date, duration.

Reads video ids from ranked.json (env FLOWROLL_DATA), batches
``videos.list`` 50 ids per call (1 quota unit each), and writes
``$FLOWROLL_DATA/yt_stats.json``:

    {"fetched_utc": ..., "n": N,
     "by_id": {"<id>": {"views", "likes", "comments", "published",
                        "duration_s", "channel", "status"}}}

Videos the API does not return (removed/private) are simply absent from
``by_id``; the exporter treats "missing" as no-data and the site renders
nothing for those.

The API key is read from $YOUTUBE_API_KEY or, failing that, from a file at
KEY_PATH (outside the repo). It is never printed, logged, or stored.

Quota: ~1,000 videos = ~20 calls = 20 units/day against a 10k/day key.
Refresh rule (YouTube API ToS): data older than REFRESH_DAYS is re-fetched;
fresher data is skipped unless --force is given.

Pure stdlib. Network access goes through one injectable opener so tests
can run fully offline.
"""
import argparse
import datetime
import json
import os
import sys
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.environ.get("FLOWROLL_DATA", os.path.join(ROOT, "data"))
KEY_PATH = os.environ.get(
    "YOUTUBE_KEY_PATH", "/opt/data/home/.config/flowroll/youtube_api_key")
API = "https://www.googleapis.com/youtube/v3/videos"
BATCH = 50
REFRESH_DAYS = 30


def parse_duration(iso):
    """ISO-8601 duration (PT17M25S) -> seconds. Returns None if unparseable."""
    if not iso or not iso.startswith("PT"):
        return None
    total = 0
    num = ""
    seen = False
    for ch in iso[2:]:
        if ch.isdigit():
            num += ch
            continue
        if ch in "HMS" and num:
            val = int(num)
            if ch == "H":
                total += val * 3600
            elif ch == "M":
                total += val * 60
            else:
                total += val
            num = ""
            seen = True
        # anything else (trailing 'Z', decimals) is ignored
    return total if seen else None


def batch_chunks(ids, size=BATCH):
    """Split ids into api-sized batches, preserving order, no duplicates."""
    seen = set()
    out = []
    for i in range(0, len(ids), size):
        chunk = [x for x in ids[i:i + size] if not (x in seen or seen.add(x))]
        if chunk:
            out.append(chunk)
    return out


def load_key():
    """API key from env or KEY_PATH file. Raises if neither is usable."""
    key = os.environ.get("YOUTUBE_API_KEY", "").strip()
    if not key and os.path.exists(KEY_PATH):
        with open(KEY_PATH, encoding="utf-8") as f:
            key = f.read().strip()
    if not key:
        raise SystemExit(
            "no YouTube API key: set $YOUTUBE_API_KEY or create " + KEY_PATH)
    return key


def extract_item(item):
    """One videos.list item -> compact stat row (pure; fixture-testable)."""
    stats = item.get("statistics", {})
    snip = item.get("snippet", {})
    status = item.get("status", {})
    duration = parse_duration(item.get("contentDetails", {}).get("duration"))
    return {
        "views": int(stats.get("viewCount", 0)),
        "likes": int(stats.get("likeCount", 0)),
        "comments": int(stats.get("commentCount", 0)),
        "published": snip.get("publishedAt", ""),
        "duration_s": duration,
        "channel": snip.get("channelTitle", ""),
        "status": status.get("privacyStatus", ""),
    }


def is_fresh(doc, refresh_days=REFRESH_DAYS):
    """True if the stored fetched_utc is within refresh_days."""
    if not doc or not doc.get("fetched_utc"):
        return False
    try:
        fetched = datetime.datetime.fromisoformat(doc["fetched_utc"])
    except ValueError:
        return False
    age = datetime.datetime.now(datetime.timezone.utc) - fetched
    return age < datetime.timedelta(days=refresh_days)


def fetch_all(key, ids, opener, sleep=time.sleep, log=print):
    """Call videos.list for every batch; return {id: stat_row}.

    ``opener(url) -> parsed_json`` is injectable for tests. One retry on
    5xx/quota-free errors per batch; the retry backs off via sleep.
    """
    by_id = {}
    for i, chunk in enumerate(batch_chunks(ids), 1):
        url = (API + "?part=snippet,statistics,contentDetails,status"
               "&maxResults=50&key=" + key + "&id=" + ",".join(chunk))
        for attempt in range(3):
            try:
                doc = opener(url)
                break
            except Exception as e:  # noqa: BLE001 - network layer
                if attempt == 2:
                    log(f"yt_enrich: batch {i} failed after retries: "
                        f"{type(e).__name__}: {e}")
                    continue
                sleep(2 * (attempt + 1))
        else:
            continue
        for item in doc.get("items", []):
            vid = item.get("id")
            if vid:
                by_id[vid] = extract_item(item)
        got = len(doc.get("items", []))
        log(f"yt_enrich: batch {i}: {got}/{len(chunk)}")
        if i * BATCH < len(ids):
            sleep(0.5)  # polite pacing; ~20 batches total
    return by_id


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data", default=DATA)
    parser.add_argument("--force", action="store_true",
                        help="re-fetch even if data is fresher than "
                             f"{REFRESH_DAYS} days")
    args = parser.parse_args(argv)

    with open(os.path.join(args.data, "ranked.json"), encoding="utf-8") as f:
        ids = [v["video_id"] for v in json.load(f)["videos"]]

    out_path = os.path.join(args.data, "yt_stats.json")
    existing = None
    if os.path.exists(out_path):
        with open(out_path, encoding="utf-8") as f:
            existing = json.load(f)
    if existing and not args.force and is_fresh(existing):
        print(f"yt_stats fresh ({existing['fetched_utc']}); "
              "use --force to re-fetch", file=sys.stderr)
        return 0

    def opener(url):
        import urllib.request
        with urllib.request.urlopen(url, timeout=30) as r:
            return json.load(r)

    key = load_key()
    by_id = fetch_all(key, ids, opener)
    doc = {
        "fetched_utc": datetime.datetime.now(datetime.timezone.utc).isoformat(),
        "n": len(by_id),
        "by_id": by_id,
    }
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(doc, f, ensure_ascii=False, indent=1)
    print(f"yt_stats: {len(by_id)}/{len(ids)} videos "
          f"-> {out_path}", file=sys.stderr)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
