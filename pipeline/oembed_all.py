#!/usr/bin/env python3
"""Resolve YouTube metadata for ALL ranked videos via oEmbed (no API key).

ranked.json -> videos_meta.json  ({id: {title, channel, dead}})
Resumable: existing entries are skipped. Polite: 0.15s spacing.
"""
import json
import os
import time
import urllib.parse
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.environ.get("FLOWROLL_DATA", os.path.join(ROOT, "data"))
IN = os.path.join(DATA, "ranked.json")
OUT = os.path.join(DATA, "videos_meta.json")
UA = "Mozilla/5.0 (flowroll-pipeline)"


def main():
    data = json.load(open(IN))
    meta = {}
    if os.path.exists(OUT):
        try:
            meta = json.load(open(OUT))
        except json.JSONDecodeError:
            meta = {}
    done = 0
    for i, row in enumerate(data["videos"]):
        vid = row["video_id"]
        if vid in meta:
            continue
        url = "https://www.youtube.com/oembed?url={}&format=json".format(
            urllib.parse.quote(f"https://www.youtube.com/watch?v={vid}"))
        ok = False
        for attempt in range(2):
            try:
                req = urllib.request.Request(url, headers={"User-Agent": UA})
                with urllib.request.urlopen(req, timeout=15) as r:
                    d = json.loads(r.read())
                meta[vid] = {"title": d.get("title", ""), "channel": d.get("author_name", ""), "dead": False}
                ok = True
                break
            except Exception:
                time.sleep(1.0 * (attempt + 1))
        if not ok:
            meta[vid] = {"title": "", "channel": "", "dead": True}
        done += 1
        if done % 50 == 0:
            json.dump(meta, open(OUT, "w"), ensure_ascii=False)
            print(f"{len(meta)} resolved ({done} this run)", flush=True)
        time.sleep(0.15)
    json.dump(meta, open(OUT, "w"), ensure_ascii=False)
    live = sum(1 for v in meta.values() if not v["dead"])
    print(f"DONE: {len(meta)} total, {live} live, {len(meta) - live} dead")


if __name__ == "__main__":
    main()
