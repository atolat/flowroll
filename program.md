# FlowRoll (working title)

Open-source, community-ranked library of free BJJ videos. "HackerTube for BJJ":
the grappling community has kept recommending the same videos for years — this
site surfaces that signal, ranks it transparently, and lets the community vote
and comment on top of it. No expert gatekeeper, no curated syllabus: an open
mat.

Interim URL: `flowroll.cachemeifyoucan.dev`. Name is a placeholder — a
"propose names" issue is in the backlog.

## Mission and principles (non-negotiable)

1. **Open source, non-commercial.** Public repo, MIT (provisional — confirm
   before repo creation). No ads, no affiliate links. The data sources (Reddit
   archive, YouTube) are only defensible for non-commercial use.
2. **Community-governed, multi-signal ranking.** Community endorsement
   (distinct recommenders across months) plus YouTube engagement quality
   (likes/views, age) — each shown separately, no magic composite. Scoring
   is transparent and documented in `docs/ranking.md`. No hidden editors.
3. **Privacy of sources.** We publish only YouTube video IDs/titles (via the
   YouTube API), mention counts, and our own labels. We never publish Reddit
   comment text, usernames, or profile data. Raw Reddit data stays on the
   Spark and never ships to the web.
4. **Small daily increments over big rewrites.** Every change is a PR with
   tests. One focused PR a day beats several half-done ones.
5. **Boring tech.** Few moving parts, cheap to run, easy to audit.
6. **Design language: cachemeifyoucan.dev.** Frontend matches Arpan's
   personal site: dark `#0a0e14` base, bokeh particle background,
   JetBrains Mono body / Chakra Petch headings / Press Start 2P accents,
   violet–sky–mint gradient accents, clean top nav. Ready-made frameworks
   only (Vite + React + TS, Tailwind v4, Mantine, Cytoscape.js, tsparticles)
   — no hand-rolled CSS layouts or canvas physics; custom code is data
   export and app wiring only.

## What the site is (M0)

A static, ranked list of BJJ videos: rank, title, channel, duration, source
mix (which subreddits recommend it), how many distinct people recommended it
across how many years, our labels (position/problem, level, gi/no-gi,
sentiment). Deployed as static files to S3 behind CloudFront on
`flowroll.cachemeifyoucan.dev`. No accounts, no writes — just the ranked list.

## Data pipeline (all runs on the Spark)

1. **Ingest** — Arctic Shift API (`arctic-shift.photon-reddit.com`) for Reddit
   history. r/bjj first (one year, then full backfill); later r/jiujitsu,
   r/brazilianjiujitsu, r/BJJWomen, r/grappling, r/bjjvideos; r/judo and
   r/wrestling only for takedown content. Polite: ~1 req/s, back off on 429
   using `X-RateLimit-Reset`. Raw data lands in `data/` (JSONL) and stays on
   the Spark.
2. **Extract** — find YouTube links (`youtube.com`, `youtu.be`, shorts, embeds)
   in titles, selftext, urls; normalize to video ID; keep the mentioning post
   as context (no author data leaves the Spark except counts).
3. **Enrich** — YouTube Data API v3 `videos.list` (50 IDs/call) for title,
   channel, duration, thumbnail, dead links. Refresh stored data within 30
   days (YouTube policy). Requires Arpan's API key.
4. **Label** — local model labels each mention: recommended for what
   (position/problem), level, gi/no-gi, positive or negative.
5. **Rank** — distinct recommenders across distinct years, not upvotes
   (archive scores are captured seconds after posting and are useless).
   Scoring formula lives in `docs/ranking.md`.
6. **Build** — render the static site from `ranked.json`.
7. **Deploy** — push static files to S3, invalidate CloudFront, from the
   Spark with AWS profile `bjj`.

## Known bias (keep visible)

r/bjj skews US, hobbyist, no-gi, Danaher/B-Team ecosystem. We show the source
mix per video and let users filter by subreddit — we do not pretend the
ranking is neutral.

## Architecture

```
[Arctic Shift] --> ingest (Python, Spark) --> raw JSONL (Spark only)
[YouTube API ] --> enrich (Python, Spark) --> videos.json
                      |
                      v
              extract + label + rank (Python, Spark) --> ranked.json
                      |
                      v
        static site build (static files, no framework at first)
                      |
                      v
        S3 (bjj-*) <-- CloudFront (bjj-*) <-- flowroll.cachemeifyoucan.dev
```

## Roles and models

- **Sensei (Hermes)** orchestrates: plans, picks issues, reviews results,
  reports, remembers. Local Qwen by default, including cron.
- **Codex CLI** is the coding worker for features, refactors, tests and infra
  code (`codex exec` in the repo, issue-sized tasks). Sensei reads its diff
  and runs the tests before opening a PR. Runs on Arpan's ChatGPT
  subscription.
- **Local Qwen** does routine work: data pipeline, labeling, small fixes,
  docs.
- **Sol** (GPT-6.2 via ChatGPT subscription) for hard design calls and
  reviewing Sensei's own big changes.
- **Claude Code** reviews only, and only when Arpan asks (pay-per-token).

## How we work

- GitHub: `atolat/flowroll` (public), fine-grained token for that repo only.
  Branch per issue, small PRs, conventional commits, secrets never in git.
  GitHub Actions runs lint + tests on every PR (free for public repos).
- Daily build cron (night): pick the top issue, hand it to Codex (or do it
  locally when it's routine), verify, open a PR, merge when CI is green,
  deploy after merge, post a 3-5 line daily report to #flowroll.
- Anything touching IAM/infra security, auth, publishing data, costs or
  licences is labelled `needs-review` and waits for Arpan.
- AWS: see `docs/aws.md`. Only `bjj-*` resources, `project=bjj` tag,
  CloudFormation/CDK in the repo, cost target a few dollars/month.
- Weekly (Sunday) post in #flowroll: what shipped, what we learned, proposed
  roadmap changes, anything blocked on Arpan.
- Learning loop: `LEARNINGS.md`, one row per experiment (date | hypothesis |
  action | result | keep/drop). Read before planning; never retry a dropped
  idea without new evidence. Arpan spot-checks the rankings every couple of
  weeks; his answer is a metric.

## Milestones

See `ROADMAP.md`. M0 (pipeline + static ranked list) is current.
