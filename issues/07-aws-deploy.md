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
