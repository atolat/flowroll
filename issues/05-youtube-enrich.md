---
title: "M0: YouTube Data API enrichment + dead-link filter"
labels: [pipeline, M0, needs-review]
---
## Acceptance
- `enrich_youtube.py` reads `data/ranked.json`, calls YouTube Data API v3 `videos.list`
  (50 ids/call, part=snippet,contentDetails,status) with Arpan's API key (env var YOUTUBE_API_KEY, never in git).
- Output `data/videos.json`: id, title, channel, duration (HH:MM:SS + seconds), published, thumbnail, status (published/private/removed).
- Rank list drops removed/unlisted; keeps published only. Refresh stored data if older than 30 days (YouTube API ToS).
- Unit test on a fixture response; network call behind a fake in tests.

## Blocked on
Arpan's YouTube Data API key (enable 'YouTube Data API v3' in his GCP project, create key, hand to Sensei — stored in env, not in the repo).
