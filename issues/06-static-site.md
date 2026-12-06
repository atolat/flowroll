---
title: "M0: Static site — the ranked list"
labels: [web, M0]
---
## Acceptance
- `site/` builds static HTML/JS from `data/ranked.json` + `data/videos.json` + `data/labels.jsonl` -> `dist/`.
- One page: ranked list, each row: rank, video title (link to YouTube), channel, duration,
  source mix (subreddits), n_recommender_posts, n_years, our labels (position/problem, level, gi, sentiment).
- Search box + filters (gi/no-gi, level, position) client-side, no backend.
- Header shows data cutoff date + link to ranking docs.
- Builds in < 30s, no framework needed (vanilla or esbuild); `make build` target.
- Lighthouse mobile: no layout shift, readable at 360px.

## Notes
This ships to S3/CloudFront in M0 — keep it a single small bundle.
