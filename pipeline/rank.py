#!/usr/bin/env python3
"""Rank videos by distinct recommenders (posts) across distinct months.

A video mentioned in many separate posts over months outranks one that got
50 mentions in a single hot thread. score = distinct posts weighted by
distinct months seen (score = posts * (1 + 0.5 * (months - 1))).

mentions.jsonl -> ranked.json
Deterministic: same input -> same bytes.
"""
import json
import os
import sys
from collections import defaultdict
from datetime import datetime, timezone

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.environ.get("FLOWROLL_DATA", os.path.join(ROOT, "data"))
IN = os.path.join(DATA, "mentions.jsonl")
OUT = os.path.join(DATA, "ranked.json")


def main():
    per = defaultdict(lambda: {"posts": set(), "months": set(), "titles": [], "flairs": set()})
    with open(IN) as f:
        for line in f:
            r = json.loads(line)
            d = per[r["video_id"]]
            d["posts"].add(r["post_id"])
            ts = r.get("created_utc")
            if ts:
                d["months"].add(datetime.fromtimestamp(ts, tz=timezone.utc).strftime("%Y-%m"))
            if r.get("post_title"):
                d["titles"].append(r["post_title"])
            if r.get("flair"):
                d["flairs"].add(r["flair"])

    rows = []
    for vid, d in per.items():
        n_posts = len(d["posts"])
        n_months = len(d["months"])
        rows.append({
            "video_id": vid,
            "n_recommender_posts": n_posts,
            "n_months": n_months,
            "score": round(n_posts * (1 + 0.5 * (n_months - 1)), 3),
            "flairs": sorted(d["flairs"]),
            "sample_titles": sorted(set(d["titles"]))[:3],
        })
    rows.sort(key=lambda r: (-r["score"], -r["n_months"], -r["n_recommender_posts"], r["video_id"]))

    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    with open(OUT, "w") as f:
        json.dump({"generated_utc": datetime.now(timezone.utc).isoformat(),
                   "n_videos": len(rows), "videos": rows}, f, ensure_ascii=False, indent=1)
    print(f"ranked {len(rows)} videos -> {OUT}", file=sys.stderr)


if __name__ == "__main__":
    main()
