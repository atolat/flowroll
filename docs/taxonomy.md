# FlowRoll taxonomy & signal design

Status: proposed (v1) — for Arpan's review before we build on top of it.
Researched 2026-12-06 from: ossbjj.org, submissionsearcher.com, digitsu.com,
traintomo.com/library, jiujitsugyms.com/instructionals, fivestripe.app,
bjj.media/map, seandmack/bjj-flow-diagram (GitHub).

## 1. What comparable sites do

| Site | Model | What to borrow |
|---|---|---|
| ossbjj.org | Curated, black-belt-vetted, **tree navigation** + search, gi/no-gi filters, timestamped notes | The tree as primary navigation; quality-gate mindset; gi/no-gi filter |
| submissionsearcher.com | ~600 categories, deep nested tree (Chokes → Guillotine → Guillotine from Half Guard), covers BJJ + wrestling + MMA, attack/defence + length filters | Tree depth; "same move from different positions" as separate leaves |
| digitsu.com | Technique graph: each technique links to positions it starts from, lands in, and counters | The graph layer (long-term): position→technique→counter edges |
| traintomo.com | 770 hand-picked videos, 16 practical buckets incl. **fundamentals** and **mindset** (i.e. not everything is a technique) | Non-technique categories must exist or the tree gets trashy |
| fivestripe.app | 26 positions / 234 techniques / 9 categories | A good size target for v1 |

Conclusions: (a) the tree is the right primary view, graph is the layer on top;
(b) every comparable either hand-curates (expensive, small) or uses a deep
expert taxonomy (hard to learn); we get the middle: **model-labeled multi-label
taxonomy over a controlled vocabulary**, with humans fixing the top-N.

## 2. The tree (v1 controlled vocabulary)

A video gets **multiple labels** — one per axis. The tree view is:
Kind → Position → Action → Technique.

### Axis 1: Kind (exactly one)
- `technique` — instruction or demonstration of a specific move/position
- `position` — overview/system of a position or range (e.g. "closed guard game")
- `drill` — concept, drill, or mechanical principle (framing, hip movement, base)
- `match` — competition footage, highlights, match breakdown
- `news` — events, rankings, interviews, drama
- `gear` — equipment, apparel
- `community` — gyms, culture, training-life, mindset
- `other`

Only `technique`/`position`/`drill` enter the main ranked list. `match`
highlights are ranked separately ("most-watched in the community" is a real
list; influencer vlog content mostly dies in `news`/`community` buckets).
This is the first line of defense against the trashy-influencer problem.

### Axis 2: Position (zero or more, controlled list)
standing, clinch, closed-guard, open-guard, spider-guard, de-la-riva,
reverse-de-la-riva, x-guard, single-leg-x, lasso-guard, butterfly-guard,
worm-guard, half-guard, deep-half-guard, lockdown, z-guard, mount,
side-control, knee-on-belly, north-south, back-control, turtle,
leg-entanglements, 50-50, 80-20, escape-context, general

### Axis 3: Action (zero or more)
submission, sweep, guard-pass, guard-retention, escape, transition,
takedown, control, concept

### Axis 4: Technique (zero or more, free text with canonical mapping)
Named techniques (armbar, triangle, rnc, kimura, omoplata, darce, guillotine,
heel-hook, kneebar, straight-ankle, z-lock, knee-cut, toreando, leg-drag,
over-under, scissor-sweep, pendulum, …). Free text at label time, then a
canonical-name mapping table (synonyms → canonical) maintained in
`site/taxonomy/names.json`. New names we've never seen get flagged for
human review, never auto-invented into the vocabulary.

### Axis 5: Level (one) — white, blue, purple, brown, black, any, unknown
### Axis 6: Gi (one) — gi, nogi, both, unknown
### Axis 7: Sentiment (one) — positive, neutral, negative (from the Reddit
mention context first; from YouTube comments later)

Labeler: local Qwen, strict JSON, one call per video (title + post context
+ YouTube title/tags once available), 2 retries, then `needs_manual`.
Top-50 rows get human review first; the rest ship as-is with a "community
labeled" marker.

## 3. Ranking v2 (multi-signal)

Replace single-signal `score = posts × months` with three separate,
visible scores — no magic composite, so the user can see WHY a video ranks:

1. **Community score** (what we have): distinct recommending posts ×
   distinct-month weight. (Existing rank.py.)
2. **Engagement quality** (YouTube Data API): like/view ratio,
   comment count, age (evergreen vs one-week trend). Like/view ratio is the
   single best "this isn't trash" filter we can get cheaply: a 2-minute
   influencer clip has 0.1% like ratio; a 20-year-old armbar tutorial with
   100k views and 15% likes does not.
3. **Relevance**: kind != technique/position/drill → excluded from the
   main list entirely (not penalized — separated).

Display: each video shows its community score prominently; engagement as a
small chip ("8.2k likes · 3.1% like/view · 2019"); a "hide under 2%
like/view" toggle for people who want the pure-signal list.

YouTube comments **sentiment** (Axis 7, later): `commentThreads.list` top 20
comments per video, local-model positive/negative, shown as a chip.
Deliberately deferred to after the Data API key is in hand and volume
costs are known (100 videos = 100 calls; full corpus = quota planning).

## 4. The graph (2026-12-06: Obsidian-style, two stages)

Arpan's direction: technique mapping should live in a **tree or Obsidian-style
graph**, not just list + filters. Design:

**v1 — co-occurrence graph (buildable now, from existing labels):**
- Nodes: positions (27, one visual class) + canonical techniques (min 2
  videos), node size ∝ video count.
- Edges: position↔technique co-occurrence from labels.jsonl, width ∝ number
  of videos labeled with both. Plain JSON computed at build time; no graph DB.
- View: force-directed layout (Obsidian aesthetic), pan/zoom/pinch, node
  search (dim non-matches), click node → side/bottom panel with its top
  videos. List ↔ graph toggle; list stays default.

**v2 — relation graph (pass-2 labeling + match-breakdown content):**
- `position —(leads_to)→ position` (transitions)
- `technique —(counters)→ technique`
- `technique —(from)→ position`, `technique —(to)→ position`
- Edge types get distinct colors; the co-occurrence edges fade to a base layer.

Storage stays plain JSON at this scale (10⁴ videos, 10³ techniques).
Precedent: digitsu.com, seandmack/bjj-flow-diagram, Obsidian graph view.
Milestone: M2 (moved up — v1 ships with M1's label data).

## 5. Data plan

- YouTube Data API v3 (needs Arpan's key): `videos.list`
  (snippet+statistics+contentDetails) every 50 ids, 30-day refresh per ToS.
  Gives: title, description, tags, publishedAt, duration, viewCount,
  likeCount, commentCount, status (dead-link filter).
- Comment backfill (Arctic Shift, Reddit side): the "watch this" mentions
  mostly live in comments — biggest remaining signal on the Reddit axis.
- Full-history backfill (2011→now): the "across years" axis only becomes
  real with full history; queue after comments.

## 6. What changes in the UI

- Tree navigation as the primary view (sidebar on desktop, collapsible
  drawer on mobile); ranked list stays as the home page.
- Filters from the axes: kind, position, gi, level, sentiment.
- Mobile: single-column cards (done in v0.2), thumb full-width.
- Video page (later): all mentions of it (who/when/what they said),
  graph neighbors (counters/led by), comment-sentiment chip.
