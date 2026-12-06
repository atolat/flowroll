---
title: "M0: Rank videos by distinct recommenders across distinct years"
labels: [pipeline, M0]
---
## Acceptance
- `rank.py` reads `data/mentions.jsonl` -> `data/ranked.json`.
- Score per video: distinct recommenders (counted as distinct posts/threads, we do not
  and must not store authors) weighted across distinct calendar years — a video
  recommended in 3 different years by different people outranks one hot week.
- Also emit per video: first_seen, last_seen, n_mentions, n_recommender_posts, n_years,
  source subreddits (r/bjj for now).
- `docs/ranking.md` documents the formula in plain words + worked example.
- Deterministic: same input -> same output; tiebreak by n_years desc, then n_mentions desc, then id.
- Unit tests on a synthetic fixture (including the "same week, same thread, 50 mentions" case that must NOT win).

## Notes
Archive `score`/`upvote_ratio` are captured seconds after posting — do not use them in the rank.
