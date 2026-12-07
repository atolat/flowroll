---
title: "Bootstrap GitHub: public repo + Actions + first push"
labels: [repo, M0, needs-review]
---
## Acceptance
- Public repo `atolat/flowroll` with: program.md, ROADMAP.md, LEARNINGS.md, LICENSE (MIT — confirm with Arpan), .gitignore (data/, *.jsonl, .env), Makefile, GitHub Actions workflow (ruff + pytest on PR + push to main).
- Fine-grained PAT scoped to this repo (contents:rw, packages:none) stored in env on the Spark, referenced by the deploy job via repo secrets (Arpan creates the secret).
- First commit = docs + pipeline code; CI green on first push.

## Status (2026-12-06)
- [x] Public repo `atolat/flowroll` created (deploy key, write-only for this repo).
- [x] History scrubbed: `pipeline/sync_codex_auth.py` removed from all commits before first push (filter-branch, refs pruned, 0 residual objects).
- [x] LICENSE (MIT) + root README.md.
- [x] First push of main.
- [ ] Fine-grained PAT for gh issues/PRs + repo secrets (Arpan adds token).
- [ ] GitHub Actions CI (ruff + tests on PR/push) — next increment.
- [ ] Makefile — next increment.
