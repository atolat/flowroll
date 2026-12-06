---
title: "M0: Label top mentions with local model"
labels: [pipeline, M0, needs-review]
---
## Acceptance
- `label_mentions.py` takes top-N videos by rank (start N=200), reads the mentioning posts' title+selftext.
- Local model (Qwen) outputs strict JSON per mention: {recommended_for, position, level: one of beginner|intermediate|advanced|any, gi: one of gi|nog|any|unknown, sentiment: one of positive|negative|mixed}.
- Results stored in `data/labels.jsonl`; idempotent (skip already labeled video ids); cost/log line per batch.
- 100% parseable: retry on malformed JSON up to 2x, then mark needs_manual.
- Sample 20 rows by hand (Arpan or Sensei) to sanity check; record agreement in LEARNINGS.md.

## Notes
Privacy: post text is processed on-device only; labels are the only output that ships.
