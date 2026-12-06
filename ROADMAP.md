# FlowRoll roadmap

Milestones from the kickoff brief + 2026-12-06 direction change (Arpan):
multi-signal ranking (Reddit + YouTube quality), taxonomy-first
organization (tree → graph, cf. ossbjj.org / digitsu.com), mobile-first UI.
Design doc: `docs/taxonomy.md`. Issue bodies drafted in `issues/`.

## M0 — Pipeline + static ranked list (nearly done)

Goal: a static page built from r/bjj history that a practitioner trusts at
a glance.

- [x] #1 Ingest one year of r/bjj posts (20,403 posts, done 2026-12-06)
- [x] #2 Extract + normalize YouTube video IDs (991 videos)
- [x] #3 Rank by distinct recommenders across months
- [x] #6 Static site v0.2: ranked list, search, sorts, mobile layout
      (live via tunnel; permanent URL in #7)
- [ ] #5 YouTube Data API enrichment: likes/views/tags/comments +
      dead-link filter (needs Arpan's API key)
- [ ] #4 → superseded by M1's taxonomy labeler (sentiment axis kept)
- [ ] #7 AWS: S3 + CloudFront + ACM + DNS, CloudFormation, `bjj-*` (needs-review)
- [ ] #8 Repo bootstrap on GitHub (needs Arpan's repo + token)
- [ ] #9 Daily build cron (proposal pending Arpan OK)
- [ ] #11 Comments backfill (r/bjj one year — most recommendations live in comments)
- [ ] #10 Full-history backfill (2011→now, then other subs)
- [ ] #12 Propose names (drop "FlowRoll")

## M1 — Taxonomy labeler + tree navigation

Goal: videos organized the way BJJ is actually organized —
Kind → Position → Action → Technique (design: `docs/taxonomy.md`).

- [ ] Multi-label taxonomy labeler (local Qwen, strict JSON, controlled
      vocab, needs_manual queue; top-50 human-reviewed)
- [ ] Canonical technique-name mapping (`site/taxonomy/names.json`)
- [ ] Tree navigation: primary view (desktop sidebar, mobile drawer)
- [ ] Filters: kind, position, gi/no-gi, level, sentiment
- [ ] Ranking v2: community score + engagement-quality chip +
      "hide low like/view" toggle; non-technique kinds separated, not
      buried
- [ ] `docs/ranking.md` published

## M2 — Graph layer (transitions & counters)

- position→position and technique→counter edges (labeler pass 2 +
  match-breakdown content)
- graph visualization (Cytoscape.js force layout), mobile-friendly
- video detail page: all mentions, graph neighbors, comment-sentiment chip

## M3 — YouTube comment sentiment

- commentThreads on top-N videos, local-model sentiment, shown as chip
- quota plan before bulk runs

## M4 — Sign-in + voting

- Accounts (Cognito), rate limits, anti-brigading
- Public votes on top of the multi-signal ranking (transparent blend)
- Privacy policy + terms (needs-review before design)

## M5 — Comments + moderation

- Threaded comments, local-model pre-moderation, report button

## M6 — Arpan's personal loop in #bjj

- Game map, weekly experiment, debriefs — FlowRoll as his study tool

Accounts (M4+) only after Arpan OKs the design.
