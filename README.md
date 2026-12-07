# FlowRoll

Open-source, community-ranked library of free BJJ videos. "HackerTube for
BJJ": the grappling community has kept recommending the same YouTube videos
for years — FlowRoll surfaces that signal, ranks it transparently, and
organizes the library by technique/position so you can find the right drill
for the right problem. No expert gatekeeper, no curated syllabus, no ads,
no affiliate links: an open mat.

> **Built by an AI agent.** This project is designed, built, and operated by
> an AI agent (Hermes Agent running a local LLM on an NVIDIA DGX Spark) under
> Arpan Tolat's direction — data pipeline, labels, site, and ops. It is part
> of the experiment: an open-source project run end-to-end by an agent, with
> the human steering goals and reviewing decisions.

## What you get

- **A ranked, filterable list** of ~1,000 BJJ videos: rank, title, channel,
  thumbnail, how many *separate posts* recommend it, across how many *months*,
  and our taxonomy chips (position / technique).
- **A technique graph** (Obsidian-style): positions and techniques as nodes,
  co-occurrence as edges — pan/zoom/pinch, search-to-focus, click a node to
  see its top videos.
- **Sections, not one soup:** learning content (techniques, positions, drills)
  is ranked separately from matches & highlights, news & interviews, and
  community/gear — so the ranked list stays about learning, not hype.

## How the ranking works

The score is transparent and documented — no hidden composite.

1. **Ingest** a year of r/bjj posts (Arctic Shift archive).
2. **Extract** every YouTube video ID mentioned (titles, selftext, links),
   keeping the mentioning post as context.
3. **Rank** by *distinct recommenders over time*: a video mentioned in many
   separate posts across many months outranks one that got 50 mentions in a
   single hot thread.
   `score = posts × (1 + 0.5 × (months − 1))` — see `pipeline/rank.py`.
4. **Label** each video with a controlled vocabulary (position, technique,
   gi/no-gi, level, sentiment) so the list can be organized and filtered.
   Labels are produced by a local LLM against a curated name map and are
   deterministic for a given input.
5. **Render** a static site.

Multi-signal, each shown separately — never a magic number: the community
score above, plus YouTube engagement (views, likes, upload date, duration —
displayed as their own values on every row), and later comment sentiment
(YouTube + Reddit).

## Data sources

- **Reddit history** — Arctic Shift API (`arctic-shift.photon-reddit.com`),
  r/bjj first; r/jiujitsu, r/brazilianjiujitsu, r/BJJWomen, r/grappling,
  r/bjjvideos later; r/judo and r/wrestling for takedown content only.
- **YouTube** — oEmbed for title/channel/thumb; Data API v3 for views,
  likes, upload date and duration (refreshed within 30 days per YouTube
  policy; the API key lives outside the repo and is never committed).

### Privacy of sources (a hard rule)

We publish only YouTube video IDs/titles, mention counts, and our own labels.
We never publish Reddit comment text, usernames, or profile data. Raw Reddit
data stays on the build machine and never ships to the web. The `data/`
directory (and everything under it) is git-ignored and is **not** part of this
repo.

## Building

Requirements: Python 3.12 (stdlib only) and Node 20+.

```sh
export FLOWROLL_DATA=/path/to/flowroll-data   # where the pipeline reads/writes
python3 -m unittest discover tests            # all pipeline + build tests
cd web && npm install && npm run build        # export data + build static site -> ../dist
```

`npm run build` = `python3 ../pipeline/export_site_data.py` (writes
`web/public/data/site.json` and `graph.json` from `ranked.json`,
`videos_meta.json`, `labels.jsonl`) then `vite build` → `dist/`.

The pipeline stages, in order (see `pipeline/README.md`):
`fetch_posts_1y.py → extract_videos.py → rank.py → oembed_all.py →
label_taxonomy.py → graph.py → export_site_data.py`.

## Frontend

Ready-made frameworks only, matching the design language of
[cachemeifyoucan.dev](https://cachemeifyoucan.dev): Vite + React + TypeScript,
Tailwind CSS v4 (theme tokens only), Mantine components, Cytoscape.js for the
graph, tsparticles for the animated background. No hand-rolled CSS layouts or
canvas physics — custom code is the data export and app wiring.

## Repository layout

- `pipeline/` — the data pipeline (Python, stdlib only).
- `web/` — the frontend app (React + Vite).
- `site/taxonomy/names.json` — the curated alias→canonical name map the
  labeler canonicalizes against.
- `tests/` — stdlib `unittest` tests for pipeline and build.
- `docs/`, `ROADMAP.md`, `program.md`, `LEARNINGS.md`, `issues/` — the
  design doc, roadmap, operating principles, and the issue backlog.

## Status

v0.3 — static site live, ~1,000 labeled videos, technique graph, list + graph
views, mobile-first. See `ROADMAP.md` for what's next. Interim domain:
`flowroll.cachemeifyoucan.dev`.

## License

MIT — see [LICENSE](LICENSE). Non-commercial by principle: the data sources
(Reddit archive, YouTube) are only defensible for non-commercial use.
