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

## Status (2026-12-07) — step 1 SHIPPED

Key provided (GCP project `sensei-516501`, 10k units/day, key lives at
`/opt/data/home/.config/flowroll/youtube_api_key` — outside the repo,
never committed; pattern guarded in `.gitignore`).

Shipped as `pipeline/yt_enrich.py` (diverges from the draft above, kept
separate from oEmbed metadata so the build stays offline):

- `videos.list` part=snippet,statistics,contentDetails, 50 ids/call (1
  unit); 991 ranked ids → 20 calls; 959 returned, 32 removed/private.
- Output `data/yt_stats.json`: per-id views, likes, comments, published,
  duration_s, channel, status + `fetched_utc` (30-day refresh guard;
  `--force` overrides).
- `pipeline/export_site_data.py` merges it: each site.json row carries
  `views` / `likes` / `published` / `duration_s` / `duration_hms` (null
  when the video has no row).
- Frontend (Vite + Mantine): the four signals render as separate visible
  values on every row (`1.2M views · 13.4k likes · 17:25 · 2026`) and a
  "Rank: most views" sort was added. Ranking formula unchanged —
  signals are separate, per the multi-signal principle.
- 24 offline tests (duration parsing, batching, retry/skip, merge,
  export) — 54/54 suite green.

Step 2 (comment sentiment via `commentThreads.list`, no OAuth needed) is
deferred to M3 until YouTube Developer Policies on derived metrics and
the 30-day refresh rule are read and confirmed. Reddit-side sentiment
(we already store the mentioning posts locally) is allowed now.
