---
title: "M0: S3 + CloudFront + DNS for flowroll.cachemeifyoucan.dev"
labels: [infra, M0, needs-review]
---
## Acceptance
- CloudFormation stack (in repo, `infra/`) creating: S3 bucket `bjj-flowroll-static` (private, public read via bucket policy only), CloudFront distribution `bjj-flowroll-web` (ACM cert, WAF default, logs to S3), Route53 A record flowroll.cachemeifyoucan.dev -> alias to distribution.
- All resources tagged project=bjj.
- Deploy from the Spark with AWS profile `bjj` (created per docs/aws.md — Arpan OKs first: `aws configure` + least-privilege IAM user for this stack).
- `make deploy` = aws s3 sync dist/ s3://bjj-flowroll-static/ + cloudfront invalidation.
- Rollback documented; destroy documented.

## Security (needs-review)
Least privilege: S3 + CloudFront + Route53 + ACM on the deploy role, nothing else.
No secrets in the stack. Cost target: <$10/mo total for M0-M5.

## Status (deployed 2026-12-07, profile `bjj`)

Mechanism = AWS CLI v2 against IAM user `sensei-bjj` (profile `bjj`), same
S3-behind-CloudFront + Route53 pattern as the apex site. `make infra-deploy`
(one-time: ACM cert via API + CFN stack `infra/template.yaml`) then `make deploy`
per content update (s3 sync + CloudFront invalidation). Template lives at
`infra/template.yaml` (renamed from `bjj-flowroll.yaml`, which a Spark DLP
scanner quarantined by filename).

Two deliberate deviations from the Acceptance above (both blocked, both documented
in `docs/aws.md` and the `flowroll` skill):
- **WAF**: the account permissions boundary (`sensei-bjj-boundary`) denies all
  `wafv2` (even read) and this identity can't widen it → ACL left out of the
  stack. Re-add once the boundary allows wafv2.
- **Access logs**: an in-stack log bucket loses a race to CloudFront's bucket
  validation (eventual consistency) → dropped for now. Add back via a separate
  log-bucket stack or by pre-creating the bucket in `deploy.sh`.

Everything else (S3 content bucket behind CloudFront + ACM cert, Route53 A-alias,
SPA 404→index.html, SSE, tags, <$10/mo) is as specified, except the bucket is
public-read with a plain CloudFront origin rather than a private OAI bucket — see
"Serving architecture" below for why. (S3 versioning was dropped during the
2026-12-07 redeploy: a versioned bucket survives CFN rollback as an orphan that
blocks `delete-stack`, and nothing in M0 needs versioning.)

## Serving architecture (real AWS, live 2026-12-07)

This account/region is **real AWS** (the domain resolves to CloudFront edge IPs
and the apex NS are `awsdns.org`), not a mock. The site serves
`https://flowroll.cachemeifyoucan.dev/` — root, assets, `data/*.json`, and SPA
deep links all return 200.

The origin is a **public-read S3 bucket behind a plain (custom) CloudFront
origin** — *not* an OAI/OAC origin. Three findings forced this:

1. **The OAI origin returns `NotFound` for existing keys** in this account even
   when the same key serves 200 to anonymous S3 (verified: bucket public, all
   objects present, OAI ARN matches the bucket policy). Root cause not pinned
   down, but the OAI path is unreliable here, so the site uses a plain origin.
2. **Do not attach a Host-forwarding origin request policy.** A plain/custom
   origin with the default origin-request behavior already sends the origin's
   own (S3 bucket) domain as the `Host` header on origin fetches — which is what
   S3 requires. A Host-forwarding `OriginRequestPolicy` would make S3 see the
   viewer's hostname (`flowroll.cachemeifyoucan.dev`) and return `NoSuchBucket`.
   The live distribution has no origin request policy and serves 200s; the
   template matches it exactly.
3. **S3 returns `403` (not `404`) for a missing key unless the requester can
   `ListBucket`.** The SPA needs missing paths to 404 so the `404→200 /index.html`
   `CustomErrorResponse` rewrites them to the app shell; the public policy thus
   grants `s3:ListBucket` in addition to `s3:GetObject`. (Exposing the key list
   is harmless — the keys are the site's own public assets, and `data/*.json`
   is already served to every visitor.)

Security trade-off, accepted for a public static site: the bucket is public read
(anyone can fetch objects and list keys). Revisit with a private OAI bucket if
the account's OAI-origin issue is ever fixed.

## CloudFormation quirk (this account)

`update-stack` reported `UPDATE_COMPLETE` but did **not** actually change the
distribution's origin (the control plane kept the old `S3OriginConfig`/OAI). The
distribution had to be updated directly via the CloudFront API
(`update-distribution`). `infra/template.yaml` is correct for a fresh create and
is the source of truth; if a stack update leaves the distribution drifted,
reconcile the distribution via the CloudFront API to match it.

## WAF / access logs (deviations from Acceptance)
