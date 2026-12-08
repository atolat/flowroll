# FlowRoll M0 infra: S3 + CloudFront + Route53 (project=bjj)

All resources are created by one CloudFormation stack: `infra/template.yaml`.
Deploy/destroy from the Spark with the AWS profile `bjj`.

## Resources (all tagged `project=bjj`, all in us-east-1)

| Resource | Name | Notes |
|---|---|---|
| S3 bucket | `bjj-flowroll-static` | versioned, SSE, **fully private** (public access block on) |
| CloudFront OAI | (auto) | only read path into the bucket |
| CloudFront dist | `bjj-flowroll-web` | redirect-to-https, TLSv1.2+, 404→index.html (SPA); no WAF, no access logs (see Deviations) |
| ACM cert | `flowroll.cachemeifyoucan.dev` | provisioned via the ACM API (not CFN); deploy script adds the DNS CNAMEs |
| Route53 | A alias `flowroll.cachemeifyoucan.dev` → distribution | in the `cachemeifyoucan.dev` zone |

Cost: ~$5–10/mo (CloudFront egress is the only variable part).

## One-time setup (done)

- IAM user `sensei-bjj` (no console access), access key pair, attached policy =
  `iam-policy.json` (least privilege: only the CloudFormation, S3, CloudFront,
  ACM, WAF and Route53 actions this stack needs; CloudFormation scoped to
  `stack/bjj-flowroll/*`).
- AWS CLI v2 on the Spark at `~/.local/bin/aws` (aarch64 build).
- Credentials in `~/.aws/credentials` under profile `bjj` (region us-east-1),
  out of the repo and out of chat. Deploy scripts use `--profile bjj`.

## Deploy

One-time infra, then a re-publish each time you change content:

```bash
make build         # export data + vite build -> dist/   (first + after changes)
make infra-deploy  # ONE-TIME: CFN stack + ACM cert validation (~10-20 min)
make deploy        # S3 sync dist/ + CloudFront invalidation  (run every publish)
make lint          # cfn-lint the CloudFormation template
```

`make infra-deploy` also requests the ACM certificate (via the ACM API —
`AWS::ACM::Certificate` is not available to CloudFormation in this account's
us-east-1), adds the DNS-validation CNAMEs to the zone itself, waits for the
cert to be issued, then deploys the stack passing the cert ARN. After that,
every content change is just `make build && make deploy`.

The site should then be live at https://flowroll.cachemeifyoucan.dev/.
First hit is cold (origin fetch) — 1–2 s, then edge-cached.

## Rollback

- **Content rollback** (bad dist/ deploy): the bucket is versioned. Easiest:
  redeploy the previous build (`git checkout <tag> && make build && make deploy`).
  Or restore specific objects from a previous version with
  `aws s3 cp s3://bjj-flowroll-static/index.html --version-id <id> .`.
- **Infra rollback**: `aws --profile bjj cloudformation rollback-stack`
  (stacks auto-rollback on failure); manual via UpdateStack with the prior template.

## Destroy

```bash
make destroy           # = ./infra/destroy.sh
aws --profile bjj cloudformation delete-stack --stack-name bjj-flowroll
```
Takes several minutes (Route53 alias record, then WAF, then the distribution,
then the buckets). The distribution must exist with no active CFAPI changes;
the log bucket empties itself after 35 days.

## Deviations from the original M0 issue (07-aws-deploy)

- Bucket is **private with an OAI** instead of "public read via bucket
  policy" — same access surface, but the bucket stays fully blocked against
  direct public access (the policy grants only CloudFront's OAI identity).
- 404 → 200 + `/index.html` so the SPA keeps working on deep links.
- **No WAF**: the account permissions boundary (`sensei-bjj-boundary`) denies all
  `wafv2` (even the read `ListWebACLs`) and this identity can't widen it, so the
  ACL is left out of the stack. Re-add `AWS::WAFv2::WebACL` + `WebACLId` once the
  boundary allows wafv2.
- **No CloudFront access logs**: an in-stack log bucket races CloudFront's
  validation — the bucket reaches CREATE_COMPLETE ~1s before the distribution,
  which still rejects it as "not a valid S3 bucket" (eventual consistency). Add
  logs back via a separate log-bucket stack, or by pre-creating the bucket in
  `deploy.sh` and referencing it by name.
