# LEARNINGS

One row per experiment/decision. Format: `date | hypothesis | action | result | keep/drop/iterate`.
Read before planning; never retry a dropped idea without new evidence.

## Rows

- 2026-12-06 | Arctic Shift `/api/posts/search` handles wide year windows fine | probed 90-day window, limit=5 → 422 "Timeout"; narrow 1-day window, limit=100 → 200 in ~2s | the server times out on expensive scans; keep per-page scan windows <= 60 days and limit=100 | keep
- 2026-12-06 | ~25k posts/year in r/bjj is cheap to pull via API pagination | 1 req/s fetch ran clean for ~5.3k posts, then sustained 422s under server load | 1 req/s is too aggressive under their load; 0.5 req/s + 60s/90s/150s escalating backoff on 422 recovers cleanly (observed: stalls resolve, cursor keeps advancing) | keep
- 2026-12-06 | Home page needs a scannable structure (hero + position grid + tree sidebar) not a raw ranked list | rebuilt home: pixel hero, 27-position grid, Mantine Tree sidebar (sections>positions>techniques, max 12 techniques), filter banner+clear, mobile drawer | verified in browser: grid/tree/section all filter the list, grid<->tree selection syncs, drawer works at 390px, graph view intact; 22 export tests + tsc clean | keep
