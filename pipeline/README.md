# FlowRoll pipeline

Data pipeline for the ranked list. All steps run on the Spark; raw data
stays on the Spark and never ships to the web (privacy rule).

## Layout

- `fetch_posts_1y.py` — r/bjj posts, 2025-12-06..2026-12-06 UTC, from the
  Arctic Shift API. Resumable: state in `data/posts_bjj_1y.state.json`,
  rows append to `data/posts_bjj_1y.jsonl`. Polite: ~0.5 req/s, 60-day
  scan window per page, backs off on 422/429 (honors X-RateLimit-Reset).
  Run: `python3 pipeline/fetch_posts_1y.py` (idempotent; safe to re-run).
- `sync_codex_auth.py` — keeps the Codex CLI auth (`~/.codex/auth.json`)
  and the Hermes openai-codex credential pool in sync with Arpan's
  ChatGPT subscription. Run when the CLI reports 401/expired or when the
  Hermes token is refreshed. Note: OpenAI rotates the refresh token on
  every refresh, so the script always writes BOTH stores atomically.

## Data flow

```
posts_bjj_1y.jsonl -> mentions.jsonl -> ranked.json -> videos.json -> site/
      (fetch)         (extract)       (rank)        (enrich)       (build)
```

Extract / rank / label / enrich / build scripts arrive with their issues
(#2, #3, #4, #5, #6).

## Rules

1. Raw Reddit data (posts/comments) never leaves the Spark.
2. Only derived data (video ids/titles via YouTube API, counts, our labels)
   is ever published.
3. Upstream calls are rate-limited and resumable; a crash is never a reason
   to re-fetch from scratch.
4. Every new pipeline file gets a unit test (offline fixtures only).
