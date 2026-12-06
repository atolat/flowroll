---
title: "Bootstrap GitHub: public repo + Actions + first push"
labels: [repo, M0, needs-review]
---
## Acceptance
- Public repo `atolat/flowroll` with: program.md, ROADMAP.md, LEARNINGS.md, LICENSE (MIT — confirm with Arpan), .gitignore (data/, *.jsonl, .env), Makefile, GitHub Actions workflow (ruff + pytest on PR + push to main).
- Fine-grained PAT scoped to this repo (contents:rw, packages:none) stored in env on the Spark, referenced by the deploy job via repo secrets (Arpan creates the secret).
- First commit = docs + pipeline code; CI green on first push.

## Blocked on
Arpan: create repo + fine-grained token (per the message Sensei sent).
