# LEARNINGS

One row per experiment/decision. Format: `date | hypothesis | action | result | keep/drop/iterate`.
Read before planning; never retry a dropped idea without new evidence.

## Rows

- 2026-12-06 | Arctic Shift `/api/posts/search` handles wide year windows fine | probed 90-day window, limit=5 → 422 "Timeout"; narrow 1-day window, limit=100 → 200 in ~2s | the server times out on expensive scans; keep per-page scan windows <= 60 days and limit=100 | keep
- 2026-12-06 | ~25k posts/year in r/bjj is cheap to pull via API pagination | 1 req/s fetch ran clean for ~5.3k posts, then sustained 422s under server load | 1 req/s is too aggressive under their load; 0.5 req/s + 60s/90s/150s escalating backoff on 422 recovers cleanly (observed: stalls resolve, cursor keeps advancing) | keep
- 2026-12-06 | Codex CLI can be authenticated from the Hermes openai-codex credential pool without interactive login | copied tokens to ~/.codex/auth.json | raw copy failed twice: (1) missing `auth_mode:"chatgpt"` made the CLI take the API-key lane (401, no bearer), (2) `last_refresh` in `...Z` millisecond form broke the CLI's datetime deserializer ("Data at line 10 column 50"); fix = run the CLI's own refresh endpoint (auth.openai.com/oauth/token, client_id app_EMoamEEZ73f0CkXaXp7hrann) with the stored refresh_token, write the returned triple (id_token/access_token/refresh_token/account_id) to auth.json AND back to the Hermes pool (refresh tokens rotate), last_refresh in `+00:00` form without 'Z' | keep — `pipeline/sync_codex_auth.py` automates this
- 2026-12-06 | `codex exec` works headless in the gateway | smoke test after auth fix: created file + DONE on gpt-6.2-sol, ~3.2k tokens, no approval needed with --sandbox danger-full-access in a git repo | works; always run with pty=true and inside a git repo | keep
