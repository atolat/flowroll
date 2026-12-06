---
title: "M0: Extract + normalize YouTube video ids from posts"
labels: [pipeline, M0]
---
## Acceptance
- `extract_videos.py` reads `data/posts_bjj_1y.jsonl` -> `data/mentions.jsonl`.
- One mention row: {post_id, created_utc, title, video_id, source_field}.
- Finds links in title, selftext, and post url: youtube.com/watch?v=, youtu.be/, youtube.com/shorts/, embeds, live; handles t=... (strip), &v=, /v/ forms, case-insensitive ids.
- Dedup: (post_id, video_id) unique; one post recommending the same video 3x = 1 mention.
- Unit tests with tricky URLs (timestamps, query params, mixed case, malformed).

## Notes
~6-10 chars base64-ish ids; validate with ^[A-Za-z0-9_-]{11}$ before keeping.
Keep the mention's post context for labeling later; never store author data.
