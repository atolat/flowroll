#!/usr/bin/env python3
"""v1 co-occurrence graph (docs/taxonomy.md section 4) — pure build-time functions.

Nodes:
  - taxonomy positions (the 27-position controlled vocabulary, one visual
    class) — a position is a node when at least one non-dead video is
    labeled with it;
  - canonical techniques — a technique is a node only when at least
    ``min_technique_videos`` non-dead videos are labeled with it (default 2).
    Techniques below the threshold still appear in the clicked panel of a
    position they co-occur with, via that position's video list.
Edges:
  - position <-> technique co-occurrence; weight = number of non-dead videos
    labeled with both. Edges to non-nodes (sub-threshold techniques) are
    dropped.
Node size is driven by ``count`` (video count); edge width by ``weight``.
Storage stays plain JSON at this scale — no graph DB.

Dead videos (``dead`` flag in videos_meta.json, or no resolved title — the
same rule the site list uses) never contribute to counts, edges or
per-node video lists.
"""
from .label_taxonomy import MULTI

POSITIONS = list(MULTI['positions'])
DEFAULT_MIN_TECHNIQUE_VIDEOS = 2
DEFAULT_MAX_NODE_VIDEOS = 25


def _is_dead(meta_row):
    return bool(meta_row.get('dead')) or not meta_row.get('title')


def _node(name, kind, count, videos, cap):
    return {
        'id': name,
        'label': name.replace('-', ' '),
        'type': kind,
        'count': count,
        'videos': videos[:cap],
    }


def build_graph(labels, ranked, meta, *,
                min_technique_videos=DEFAULT_MIN_TECHNIQUE_VIDEOS,
                max_node_videos=DEFAULT_MAX_NODE_VIDEOS):
    """Compute the co-occurrence graph.

    labels: {video_id: label row} — label rows carry ``positions`` and
      ``techniques`` lists (canonical names from site/taxonomy/names.json).
    ranked: ranked rows (``video_id``, ``score``), best score first; the
      per-node video lists preserve this order, so they are "top videos".
    meta: {video_id: {'title': ..., 'dead': ...}}.

    Returns a JSON-serializable dict:
      {'nodes': [{'id', 'label', 'type', 'count', 'videos'}],
       'edges': [{'source', 'target', 'weight'}],
       'n_videos': <non-dead labeled videos used>,
       'min_technique_videos': <threshold>}
    """
    position_count = {}
    technique_count = {}
    edge_count = {}
    node_videos = {}
    used = 0

    for row in ranked:
        label = labels.get(row['video_id'])
        if not label:
            continue
        if _is_dead(meta.get(row['video_id'], {})):
            continue
        used += 1
        positions = {p for p in label.get('positions') or ()
                     if isinstance(p, str) and p}
        techniques = {t for t in label.get('techniques') or ()
                      if isinstance(t, str) and t.strip()}
        for p in positions:
            position_count[p] = position_count.get(p, 0) + 1
            node_videos.setdefault(p, []).append(row['video_id'])
        for t in techniques:
            technique_count[t] = technique_count.get(t, 0) + 1
            node_videos.setdefault(t, []).append(row['video_id'])
        for p in positions:
            for t in techniques:
                key = (p, t)
                edge_count[key] = edge_count.get(key, 0) + 1

    nodes = []
    for p in POSITIONS:  # fixed order: the controlled vocabulary
        count = position_count.get(p, 0)
        if count:
            nodes.append(_node(p, 'position', count, node_videos[p], max_node_videos))
    for t in sorted(technique_count, key=lambda name: (-technique_count[name], name)):
        count = technique_count[t]
        if count < min_technique_videos:
            continue
        nodes.append(_node(t, 'technique', count, node_videos[t], max_node_videos))

    node_ids = {n['id'] for n in nodes}
    edges = [{'source': p, 'target': t, 'weight': weight}
             for (p, t), weight in sorted(edge_count.items(),
                                          key=lambda kv: (-kv[1], kv[0]))
             if p in node_ids and t in node_ids]

    return {
        'nodes': nodes,
        'edges': edges,
        'n_videos': used,
        'min_technique_videos': min_technique_videos,
    }
