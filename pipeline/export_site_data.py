#!/usr/bin/env python3
"""Build-time data export for the web/ (Vite + React) frontend.

Reads the three READ-ONLY data files (env FLOWROLL_DATA, default ./data):
  ranked.json       — community-scored videos (score, n_recommender_posts,
                      n_months, sample_titles), best first
  videos_meta.json  — {video_id: {title, channel, dead}} (YouTube oEmbed)
  labels.jsonl      — taxonomy labels (kind, positions, techniques, ...)
  yt_stats.json     — optional: YouTube Data API v3 stats (views, likes,
                      comments, published, duration) from yt_enrich.py

Writes (frontend fetches both at runtime — no SSR, no backend):
  web/public/data/site.json  — merged rows (kind/positions/techniques/dead/
                               score/...), sorted by score (dead last)
  web/public/data/graph.json — co-occurrence graph, built by
                               pipeline/graph.py (positions + techniques
                               with >=2 videos, dead-aware)

Pure stdlib, offline. The labeler may rewrite labels.jsonl while a build
runs, so a possibly truncated last line is skipped rather than fatal.
"""
import argparse
import json
import os
import sys
from collections import Counter

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)
from pipeline import graph as graph_mod
from pipeline import curate as curate_mod

# The four kind sections of the site, in display order. The web frontend
# renders sections from this list (exported in site.json), not a local copy.
SECTIONS = [
    {"id": "mat", "title": "Techniques & positions",
     "kinds": ["technique", "position", "drill"]},
    {"id": "match", "title": "Matches & highlights", "kinds": ["match"]},
    {"id": "news", "title": "News & interviews", "kinds": ["news"]},
    {"id": "community", "title": "Community, gear & other",
     "kinds": ["community", "gear", "other"]},
]


def load_labels(path):
    """Read labels.jsonl into {video_id: row}.

    Blank lines and unparseable (e.g. truncated) lines are skipped: every
    complete line is valid input, an in-flight rewrite must not fail the
    build.
    """
    labels = {}
    if not os.path.exists(path):
        return labels
    with open(path, encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            try:
                row = json.loads(line)
            except json.JSONDecodeError:
                continue
            labels[row["video_id"]] = row
    return labels


def hms(seconds):
    """Seconds -> 'HH:MM:SS' (hours omitted when 0); None passthrough."""
    if not isinstance(seconds, (int, float)):
        return None
    s = int(seconds)
    h, rem = divmod(s, 3600)
    m, s2 = divmod(rem, 60)
    return (f"{h}:{m:02d}:{s2:02d}" if h else f"{m}:{s2:02d}")


def build_tree(videos, max_techniques=12):
    """Kind -> position -> technique navigation tree (counts, no dead rows).

    ``videos`` are the merged site rows (kind/positions/techniques/dead).
    The mat section lists the 27-position controlled vocabulary in
    vocabulary order (only positions with >=1 video), each with its top
    techniques by video count. Other sections carry only their count.
    """
    tree = []
    for sec in SECTIONS:
        rows = [v for v in videos
                if not v["dead"] and v["kind"] in sec["kinds"]]
        node = {"id": sec["id"], "label": sec["title"], "count": len(rows),
                "positions": []}
        if sec["id"] == "mat":
            per_pos = {}
            for v in rows:
                for p in v["positions"]:
                    per_pos.setdefault(p, []).append(v)
            for p in graph_mod.POSITIONS:
                if p not in per_pos:
                    continue
                pv = per_pos[p]
                techs = Counter()
                for v in pv:
                    for t in v["techniques"]:
                        techs[t] += 1
                node["positions"].append({
                    "id": p,
                    "label": p.replace("-", " "),
                    "count": len(pv),
                    "techniques": [
                        {"id": t, "label": t.replace("-", " "), "count": c}
                        for t, c in sorted(techs.items(),
                                           key=lambda kv: (-kv[1], kv[0]))[:max_techniques]
                    ],
                })
        tree.append(node)
    return tree


def merge_videos(ranked, meta, labels, yt=None):
    """Merge ranked rows with YouTube metadata + taxonomy labels.

    Returns (videos, resolved, unresolved): videos sorted by score
    descending with dead videos last (the same rule the v0.2 site used),
    each row carrying title/channel/thumb/dead/kind/positions/techniques.
    ``yt`` (optional) maps video_id -> stats row from yt_stats.json;
    missing ids get nulls — each signal stays separately visible.
    """
    yt = yt or {}
    videos = []
    ok = dead = 0
    for row in ranked:
        vid = row["video_id"]
        m = meta.get(vid, {})
        label = labels.get(vid, {})
        y = yt.get(vid)
        dead_flag = bool(m.get("dead")) or not m.get("title")
        if m.get("title"):
            ok += 1
        else:
            dead += 1
        videos.append({
            **row,
            "title": m.get("title") or f"(unlisted/removed video {vid})",
            "channel": m.get("channel", ""),
            "thumb": f"https://i.ytimg.com/vi/{vid}/mqdefault.jpg"
            if not dead_flag else "",
            "dead": dead_flag,
            "kind": label.get("kind", "unknown"),
            # gi: gi|nogi|both|unknown (labeler field; unknown = not stated)
            "gi": label.get("gi") or "unknown",
            "positions": label.get("positions") or [],
            "techniques": label.get("techniques") or [],
            "needs_manual": bool(label.get("needs_manual")),
            # sentiment is the Reddit-side stance from the labeler (allowed;
            # YouTube comment sentiment is a separate, policy-gated axis)
            "sentiment": label.get("sentiment") or None,
            "views": y.get("views") if y else None,
            "likes": y.get("likes") if y else None,
            "published": (y or {}).get("published") or None,
            "duration_s": (y or {}).get("duration_s"),
            "duration_hms": hms((y or {}).get("duration_s")),
        })
    videos.sort(key=lambda v: (v["dead"], -v["score"]))
    return videos, ok, dead


def build_site_payload(ranked_doc, meta, labels, yt=None, curation=None):
    """Assemble the site.json payload (list view input).

    ranked_doc is the parsed ranked.json (``generated_utc``, ``n_videos``,
    ``videos`` rows, best first). ``yt`` is the ``by_id`` map from
    yt_stats.json (optional). ``curation`` (optional) is the
    {video_id: verdict} map from curation.jsonl; videos the curation pass
    dropped (off_topic / mma by default) are removed before merge so the
    site never lists them. Uncurated videos stay listed. The fetch
    timestamp is set by the caller on the returned payload.
    """
    ranked = ranked_doc["videos"]
    if curation is not None:
        ranked = curate_mod.filtered_ranked(ranked, curation)
    excluded = ranked_doc.get("n_videos", len(ranked)) - len(ranked)
    videos, ok, dead = merge_videos(ranked, meta, labels, yt or {})
    return {
        "generated_utc": ranked_doc.get("generated_utc", ""),
        "n_videos": len(videos),
        "n_total_recommended": ranked_doc.get("n_videos", len(videos)),
        "n_curation_excluded": excluded,
        "top_n": len(videos),
        "resolved": ok,
        "unresolved": dead,
        # full 27-position controlled vocabulary, for the position filter
        "positions": list(graph_mod.POSITIONS),
        # kind sections + kind->position->technique navigation tree
        "sections": SECTIONS,
        "tree": build_tree(videos),
        "yt_fetched_utc": (yt or {}).get("fetched_utc"),
        "videos": videos,
    }


def write_json(path, payload):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(payload, f, ensure_ascii=False, separators=(",", ":"))


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data",
                        default=os.environ.get("FLOWROLL_DATA",
                                               os.path.join(ROOT, "data")),
                        help="data dir (default: $FLOWROLL_DATA or ./data)")
    parser.add_argument("--out",
                        default=os.path.join(ROOT, "web", "public", "data"),
                        help="output dir (default: web/public/data)")
    args = parser.parse_args(argv)

    with open(os.path.join(args.data, "ranked.json"), encoding="utf-8") as f:
        ranked_doc = json.load(f)
    ranked = ranked_doc["videos"]
    meta_path = os.path.join(args.data, "videos_meta.json")
    meta = (json.load(open(meta_path, encoding="utf-8"))
            if os.path.exists(meta_path) else {})
    labels = load_labels(os.path.join(args.data, "labels.jsonl"))
    yt_path = os.path.join(args.data, "yt_stats.json")
    yt_doc = (json.load(open(yt_path, encoding="utf-8"))
              if os.path.exists(yt_path) else None)
    # Curation is optional and rolls out progressively: without the file the
    # site behaves exactly as before; with it, dropped videos (off_topic /
    # mma by default) leave both the list view and the graph.
    curation_path = os.path.join(args.data, curate_mod.PUBLIC)
    curation = (load_labels(curation_path) if os.path.exists(curation_path)
                else None)

    site = build_site_payload(ranked_doc, meta, labels,
                              (yt_doc or {}).get("by_id"), curation)
    site["yt_fetched_utc"] = (yt_doc or {}).get("fetched_utc")
    # Same scope/order as the list: ranked order (score desc), dead-aware,
    # minus curation-dropped videos.
    graph = graph_mod.build_graph(labels,
                                  curate_mod.filtered_ranked(ranked, curation),
                                  meta)

    write_json(os.path.join(args.out, "site.json"), site)
    write_json(os.path.join(args.out, "graph.json"), graph)
    curation_note = (f", curation: {site['n_curation_excluded']} excluded"
                     if curation is not None else "")
    print(f"exported {len(site['videos'])} videos "
          f"({site['resolved']} resolved, {site['unresolved']} dead)"
          f"{curation_note}, "
          f"graph: {len(graph['nodes'])} nodes / {len(graph['edges'])} edges "
          f"-> {args.out}", file=sys.stderr)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
