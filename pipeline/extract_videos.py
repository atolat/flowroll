#!/usr/bin/env python3
"""Extract YouTube video ids from r/bjj post title/selftext/url.

posts_*.jsonl -> mentions.jsonl
One mention per (post_id, video_id) pair. Privacy: raw post text stays on disk;
mentions carry only post id + date + title (for labeling later) + video id.
"""
import json
import os
import re
import sys
from collections import Counter

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.environ.get("FLOWROLL_DATA", os.path.join(ROOT, "data"))
IN_GLOB = "posts_bjj_*.jsonl"
OUT = os.path.join(DATA, "mentions.jsonl")

ID_RE = re.compile(r"^[A-Za-z0-9_-]{11}$")

# order matters: try specific hosts/patterns
PATTERNS = [
    re.compile(r"(?:youtube\.com|youtube-nocookie\.com)/(?:watch\?(?:[^#\s<]*&)?v=|v/|shorts/|embed/|live/)([A-Za-z0-9_-]{11})"),
    re.compile(r"youtu\.be/([A-Za-z0-9_-]{11})"),
]


def extract_ids(text):
    if not text:
        return []
    found = []
    for pat in PATTERNS:
        for m in pat.finditer(text):
            vid = m.group(1)
            if ID_RE.match(vid):
                found.append(vid)
    return found


def main():
    import glob
    seen = set()
    rows = []
    by_post = Counter()
    for path in sorted(glob.glob(os.path.join(DATA, IN_GLOB))):
        with open(path) as f:
            for line in f:
                line = line.strip()
                if not line:
                    continue
                try:
                    post = json.loads(line)
                except json.JSONDecodeError:
                    continue
                ids = (
                    extract_ids(post.get("title"))
                    + extract_ids(post.get("selftext"))
                    + extract_ids(post.get("url"))
                )
                if not ids:
                    continue
                for vid in set(ids):
                    key = (post["id"], vid)
                    if key in seen:
                        continue
                    seen.add(key)
                    rows.append({
                        "post_id": post["id"],
                        "created_utc": post.get("created_utc"),
                        "post_title": post.get("title", "")[:300],
                        "flair": post.get("link_flair_text") or "",
                        "video_id": vid,
                    })
                    by_post[post["id"]] += 1
    with open(OUT, "w") as f:
        for r in rows:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
    vids = {r["video_id"] for r in rows}
    print(
        f"mentions={len(rows)} distinct_videos={len(vids)} "
        f"posts_with_videos={len(by_post)} -> {OUT}",
        file=sys.stderr,
    )


if __name__ == "__main__":
    main()
