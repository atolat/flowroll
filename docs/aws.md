# FlowRoll M0 infra: S3 + CloudFront + Route53 (project=bjj)

All resources are created by one CloudFormation stack: `infra/bjj-flowroll.yaml`.
Deploy/destroy from the Spark with the AWS profile `bjj`.

## Resources (all tagged `project=bjj`, all in us-east-1)

| Resource | Name | Notes |
|---|---|---|
| S3 bucket | `bjj-flowroll-static` | versioned, SSE, **fully private** (public access block on) |
| CloudFront OAI | (auto) | only read path into the bucket |
| CloudFront dist | `bjj-flowroll-web` | redirect-to-https, TLSv1.2+, WAF, access logs, 404→index.html (SPA) |
| ACM cert | `flowroll.cachemeifyoucan.dev` | DNS validation — deploy script adds the CNAMEs automatically |
| WAF v2 ACL | `bjj-flowroll-waf` | AWSManagedRulesCommonRuleSet (count mode) |
| S3 log bucket | `bjj-flowroll-cflogs-logs` | CF access logs, 35-day auto-expire (so destroy works) |
| Route53 | A alias `flowroll.cachemeifyoucan.dev` → distribution | in the `cachemeifyoucan.dev` zone |

Cost: ~$5–10/mo (CloudFront egress is the only variable part).

## One-time setup (Arpan)

1. Create an IAM user `bjj-deploy` (no console access) with an access key pair,
   attached to the policy in `iam-policy.json` (least privilege: only the
   CloudFormation, S3, CloudFront, ACM, WAF and Route53 actions this stack
   needs).
2. Install the AWS CLI on the Spark:
   ```bash
   cd /tmp && curl -sSL "https://awscli.amazonaws.com/awscli-exe-linux-aarch64.zip" -o awscliv2.zip
   unzip -q awscliv2.zip && sudo ./aws/install   # or: pip install awscli
   ```
3. Put the keys on the Spark, out of the repo and out of chat:
   ```bash
   mkdir -p /opt/data/aws && chmod 700 /opt/data/aws
   # /opt/data/aws/bjj_credentials  (chmod 600), format:
   [bjj]
   aws_access_key_id = AKIA...
   aws_secret_access_key = ...
   region = us-east-1
   ```
   The deploy scripts use `--profile bjj`.

## Deploy

One-time infra, then a re-publish each time you change content:

```bash
make build         # export data + vite build -> dist/   (first + after changes)
make infra-deploy  # ONE-TIME: CFN stack + ACM cert validation (~10-20 min)
make deploy        # S3 sync dist/ + CloudFront invalidation  (run every publish)
make lint          # cfn-lint the CloudFormation template
```

`make infra-deploy` also adds the ACM DNS-validation CNAMEs to the zone itself
and waits for the cert to be issued. After that, every content change is just
`make build && make deploy`.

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
