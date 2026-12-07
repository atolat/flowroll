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
- [x] #5 YouTube Data API enrichment, step 1 (2026-12-07): views, likes,
      upload date, duration via Data API v3 (20 batch calls), shown as
      separate visible signals per row + "most views" sort; dead-link
      filter already in place. Comment sentiment = M4 (policy review first).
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

- [x] Multi-label taxonomy labeler (local Qwen, strict JSON, controlled
      vocab, needs_manual queue; 991/991 labeled 2026-12-06, 12 offline tests)
- [x] Canonical technique-name mapping (`site/taxonomy/names.json`, 217
      entries; ~307 unpublished names in the review sidecar)
- [ ] Tree navigation: primary view (desktop sidebar, mobile drawer)
- [x] Filters v1: kind sections + position dropdown (gi/level later)
- [x] Ranking v0.3: community score + non-technique kinds in their own
      sections; dead-link filter (oEmbed, 38 dead of 991)
- [x] Frontend v0.3 (2026-12-06): framework rewrite to Vite + React +
      TypeScript with Mantine v7, Tailwind v4, tsparticles — replaces the
      single-file `site/build.py` (deleted); build-time data export
      (`pipeline/export_site_data.py`) writes `dist/data/{site,graph}.json`,
      fetched at runtime; design language matched to cachemeifyoucan.dev
      (dark token set, bokeh background, Chakra Petch / JetBrains Mono /
      Press Start 2P)
- [x] Ranking v2: YouTube engagement shown as separate visible signals
      (views · likes · duration · year per row) + "most views" sort
      (2026-12-07; #5 API key)
- [x] Curation & relevance gate (2026-12-07): `pipeline/curate.py` LLM pass
      (`curation.jsonl`: relevant/domain/usefulness/reason/confidence);
      export drops off_topic + mma from list AND graph (EXCLUDED_DOMAINS
      one-line policy; judo/wrestling kept — takedown content BJJ trains);
      progressive rollout (uncurated stays listed); 13 offline tests green;
      full 991 pass + browser verification DONE — 907 kept / 84 excluded
      (53 off-topic, 31 MMA), hero curation line renders, junk gone
- [ ] `docs/ranking.md` published

## M2 — Graph layer (transitions & counters)

- [x] Graph visualization v1 (2026-12-06, with frontend v0.3): Cytoscape.js
  position ⇄ technique co-occurrence graph (react-cytoscapejs + cytoscape,
  cose force layout — no custom canvas/physics), node size/font ∝ video
  count, edge width ∝ shared videos, search dims non-matches, click node →
  top-10 videos panel (side card desktop / bottom sheet mobile)
- [ ] position→position and technique→counter edges (labeler pass 2 +
  match-breakdown content)
- [ ] video detail page: all mentions, graph neighbors, comment-sentiment chip

## M3 — Video notes + resource wiki (Arpan request, 2026-12-07)

Goal: FlowRoll doubles as a study base — structured notes on the videos
it ranks, plus a wiki for other good resources (articles, threads, books),
organized and searchable the same way.

- [ ] Design: studied (2026-12-07) — `docs/study-notes-design.md`
      (recall-first hybrid: inline notes + wiki view + study toggle;
      31 sources, refs spot-verified)
- [x] Transcript spike (done 2026-12-07): faster-whisper installed
      (tools python 3.14, user site). Probe on Danaher ankle-lock
      lesson: large-v3 int8 CPU RTF 0.94 (quality: excellent, names
      occasionally mangled); turbo int8 CPU RTF 0.23 (quality close).
      Caption coverage of the 521 learnable videos: only ~4% (Data
      API `caption` field — check that field, not captionTracks
      emptiness alone). Learnable pool = 80.3 h audio, avg 9.2 min,
      242 videos <5 min. Verdict: CPU turbo full batch ≈ 19 h
      overnight is the viable path; CT2 CUDA wheel on GB10
      (aarch64/Blackwell, cp314) not worth the setup risk for ~4 h.
      PyAV 19 pitfall: `av.open` no longer takes `metadata_errors` —
      decode via AudioResampler + ravel() to a 1-D float32 array and
      pass to transcribe().
- [ ] M3 pipeline: `pipeline/transcribe.py` — yt-dlp audio → decode →
      turbo int8 → word-timestamped transcript JSONL in data dir,
      resume-safe, skip dead/age-restricted, large-v3 rerun queue for
      flagged transcripts; then note generation (qwen) per the
      design brief
- [ ] Captions: for the ~20 learnable videos that DO have captions,
      pull timedtext (Data API) as a higher-quality transcript;
      everything else is whisper (see spike above)
- [ ] Note generation: local-model structured notes from transcripts
      (key points, technique cues, timestamps) — every claim must trace
      to transcript text before display (same verify discipline as
      labeling)
- [ ] Present video notes: notes section in the video detail page;
      notes inherit the video's taxonomy (position/technique) so they
      surface next to the videos they explain
- [ ] Resource wiki: notes on non-video resources — new content type
      alongside videos; requires source URL + one-line why-it's-good;
      same taxonomy tagging so a position page shows its best videos
      AND its best external resources
- [ ] Presentation: wiki section on the site (search + position/
      technique browse); decision: per-video notes inline vs. separate
      study view

## M4 — YouTube comment sentiment

- PREREQ (Arpan, 2026-12-06): read YouTube Developer Policies on derived
  metrics + the 30-day refresh rule before building; Reddit-side sentiment
  is already allowed
- commentThreads on top-N videos, local-model sentiment, shown as chip
- quota plan before bulk runs

## M5 — Sign-in + voting

- Accounts (Cognito), rate limits, anti-brigading
- Public votes on top of the multi-signal ranking (transparent blend)
- Privacy policy + terms (needs-review before design)

## M6 — Comments + moderation

- Threaded comments, local-model pre-moderation, report button

## M7 — Arpan's personal loop in #bjj

- Game map, weekly experiment, debriefs — FlowRoll as his study tool

Accounts (M5+) only after Arpan OKs the design.
