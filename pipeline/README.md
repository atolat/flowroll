# FlowRoll pipeline

Data pipeline for the ranked list. All steps run on the Spark; raw data
stays on the Spark and never ships to the web (privacy rule).

## Layout

- `fetch_posts_1y.py` — r/bjj posts, 2025-12-06..2026-12-06 UTC, from the
  Arctic Shift API. Resumable: state in `data/posts_bjj_1y.state.json`,
  rows append to `data/posts_bjj_1y.jsonl`. Polite: ~0.5 req/s, 60-day
  scan window per page, backs off on 422/429 (honors X-RateLimit-Reset).
  Run: `python3 pipeline/fetch_posts_1y.py` (idempotent; safe to re-run).
- `rank.py` — `mentions.jsonl -> ranked.json`. Score = distinct
  recommenders (posts) weighted by distinct months:
  `posts × (1 + 0.5 × (months − 1))`. Deterministic.

## Data flow

```
posts_bjj_1y.jsonl -> mentions.jsonl -> ranked.json -> videos_meta.json
     (fetch)            (extract)         (rank)        (oembed_all.py)
        -> labels.jsonl -> yt_stats.json -> (export) -> dist/
             (label)      (yt_enrich)        (export_site_data.py)
```

- `oembed_all.py` — oEmbed title/channel/thumb per video id; marks dead.
- `label_taxonomy.py` — taxonomy labels vs `site/taxonomy/names.json`;
  `needs_manual` rows are the review queue, not rejections.
- `graph.py` — position × technique co-occurrence graph (shared by the
  exporter).
- `yt_enrich.py` — YouTube Data API v3 videos.list (50 ids/call, 1 unit):
  views, likes, comments, published, duration -> `yt_stats.json`.
  Re-fetches only when older than 30 days (YouTube ToS); `--force` to
  override. API key from `$YOUTUBE_API_KEY` or a local key file — never
  committed, never printed.
- `export_site_data.py` — merges ranked/meta/labels/yt_stats into
  `web/public/data/site.json` + `graph.json` (run via `npm run build` in
  `web/`).
- `transcribe.py` — M3 transcript pipeline over the learnable pool
  (curation `usefulness == learnable` AND not dead, ordered by rank):
  yt-dlp CLI bestaudio -> PyAV `AudioResampler` (s16/mono/16 kHz) ->
  faster-whisper (`large-v3-turbo` int8, `word_timestamps=True`) ->
  `data/transcripts.jsonl` (one row per video_id; per-word start/end for
  tap-to-seek). Resume-safe (existing rows skipped; `--only` re-
  transcribes in place); `--limit`, `--model large-v3` for the rerun
  queue; dead/private/age-restricted land in
  `transcripts.skipped.private.jsonl` (0o600) and count as done. Audio
  deleted after unless `--keep-audio`. Needs a python with faster-whisper +
  av installed (the local 3.14 tools interpreter); the whisper model loads
  once per run (turbo int8).

## Rules

1. Raw Reddit data (posts/comments) never leaves the Spark.
2. Only derived data (video ids/titles via YouTube API, counts, our labels)
   is ever published.
3. Upstream calls are rate-limited and resumable; a crash is never a reason
   to re-fetch from scratch.
4. Every new pipeline file gets a unit test (offline fixtures only).
