# FlowRoll roadmap

Milestones are from the kickoff brief; issues live in GitHub (issue bodies are
drafted in `issues/` until the repo + token exist).

## M0 — Pipeline + static ranked list (current)

Goal: one ranked static page at `flowroll.cachemeifyoucan.dev`, built from
r/bjj history, that a BJJ practitioner would trust at a glance.

- [ ] #1 Ingest one year of r/bjj posts from Arctic Shift (in progress 2026-12-06)
- [ ] #2 Extract + normalize YouTube video IDs from posts (title/selftext/url)
- [ ] #3 Rank by distinct recommenders across distinct years
- [ ] #4 Label top mentions with local model (position/problem, level, gi/no-gi, sentiment)
- [ ] #5 YouTube Data API enrichment (needs Arpan's API key) + dead-link filter
- [ ] #6 Static site: ranked list (build + render)
- [ ] #7 AWS: S3 + CloudFront + ACM + DNS for flowroll.cachemeifyoucan.dev (CloudFormation, `bjj-*`, needs-review)
- [ ] #8 Repo bootstrap: git init, LICENSE, GitHub Actions lint+tests, push when token exists
- [ ] #9 Daily build cron (proposal pending Arpan OK)
- [ ] #10 Backfill: full r/bjj history (then other subreddits)
- [ ] #11 Comments backfill (r/bjj, one year first — most recommendations live in comments)
- [ ] #12 Propose names (drop "FlowRoll" working title)

## M1 — Position tree + filters

- Position/technique tree navigation (guard, back, legs, takedowns, …)
- Filters: gi/no-gi, level, "recommended for", source subreddit, era
- Ranking docs page (`docs/ranking.md` published)

## M2 — Sign-in + voting

- Accounts (Cognito), rate limits, anti-brigading
- Public votes on top of the community-signal ranking (transparent blend)
- Privacy policy + terms (needs-review before design)

## M3 — Comments + moderation

- Threaded comments, local-model pre-moderation, report button

## M4 — Arpan's personal loop in #bjj

- Game map, weekly experiment, debriefs — FlowRoll as his study tool

Accounts (M2+) only after Arpan OKs the design.
