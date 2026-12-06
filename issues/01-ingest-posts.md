---
title: "M0: Ingest one year of r/bjj posts from Arctic Shift"
labels: [pipeline, M0]
---
## Acceptance
- `data/posts_bjj_1y.jsonl`: one JSON object per post, created_utc in [2025-12-06, 2026-12-06] UTC.
- Fields: id, created_utc, title, selftext, url, flair, score, num_comments.
- Fetcher is idempotent and resumable (state file + cursor; re-runs skip seen ids).
- Polite to the upstream: ~0.5 req/s, honors 429 `X-RateLimit-Reset`, backs off on 422 timeout, retries gaps by stepping forward.
- Log line per page; final DONE line with total count.

## Notes
Arctic Shift API: `GET /api/posts/search?subreddit=bjj&sort=asc&limit=100&after=<epoch>&before=<epoch>`.
Keep per-page scan window <= 60 days to keep server-side timeouts down.
Raw data stays on the Spark, never in git.
