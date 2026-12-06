---
title: "Ops: daily build cron in #flowroll"
labels: [ops, M0, needs-review]
---
## Acceptance
- Cron (night, e.g. 03:00 PT): pick top open M0 issue -> implement (local Qwen for routine, Codex for code) -> verify (tests + spot check) -> PR -> merge if CI green -> deploy -> post 3-5 line daily report to #flowroll (what shipped, what's next, anything blocked).
- If nothing safe to do, post a short status instead of forcing a change.
- Report includes: data row counts, rank top-5 drift vs yesterday, any upstream failures.

## Blocked on
Arpan OK on cadence + channel (proposal posted in #flowroll).
