---
title: "M0: Backfill full r/bjj history (then other subs)"
labels: [pipeline, M0]
---
## Acceptance
- Reuse the 1-year fetcher (parameterized subreddit + window) to pull all of r/bjj (2011 -> now).
- Volume: ~1M+ posts expected; plan the chunking (year windows) and estimate API calls before starting.
- Same privacy rule: raw stays on Spark.
- Then run extract/rank/label/enrich over the full set; compare old-vs-new top-50, record drift in LEARNINGS.md.
- Later subs (separate PRs): r/jiujitsu, r/brazilianjiujitsu, r/BJJWomen, r/grappling, r/bjjvideos; r/judo + r/wrestling only for takedown-tagged content.

## Notes
This is where the "across how many years" ranking signal really starts to matter.
