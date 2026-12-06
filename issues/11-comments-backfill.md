---
title: "M0: Comments backfill (r/bjj, one year first)"
labels: [pipeline, M0]
---
## Acceptance
- Fetch comments for the 1-year post set (Arctic Shift `/api/comments/search?link_id=...`), same privacy + politeness rules.
- Extract video links from comment bodies; feed into the same mentions/rank pipeline (source=comment).
- Re-rank: expect the list to shift — top-50 diff logged in LEARNINGS.md.
- Volume check first: sample 100 posts, count comment rows, estimate total API calls before committing.

## Notes
Most "you should watch X" content lives in comments, not post bodies — this is likely the single biggest ranking-quality improvement in M0.
