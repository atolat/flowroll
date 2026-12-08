#!/usr/bin/env bash
# Deploy FlowRoll to AWS (one-shot; from anywhere). AWS profile: bjj, us-east-1.
#
# Account reality (verified 2026-12-08, do not "simplify" away):
#   * The permissions boundary allows cloudformation:UpdateStack on the
#     EXISTING bjj-flowroll stack only — CreateStack/DeleteStack are denied,
#     so the stack can never be rebuilt or replaced.
#   * Every CloudFormation update of the stack's Distribution resource is
#     rejected by CloudFront (CNAME re-validation) and the stack rolls back
#     to UPDATE_ROLLBACK_COMPLETE. The stack's stored template
#     (infra/template.yaml, OAI/OAC baseline) therefore can never reach the
#     working physical config, and the physical resources intentionally do
#     NOT match the stored state. Do NOT edit the template to match the
#     working config — an update that matches state is the update that
#     fails; the OAI baseline keeps the stored state stable.
#   * The source of truth for the LIVE config is infra/dist-canonical.json
#     plus the S3/CloudFront API calls in step [3/4] below, which force the
#     canonical bucket policy and reconcile the distribution. They are
#     idempotent: no-ops when the physical state already matches.
#
# So this script does NOT run `cloudformation deploy`. It checks the stack
# and its certificate (health), syncs content, reconciles the physical
# state, and invalidates. Everyday content re-publish (no reconcile needed)
# is infra/publish.sh.
set -euo pipefail
command -v aws >/dev/null 2>&1 || export PATH="$HOME/.local/bin:$PATH"
export AWS_PROFILE=bjj
export AWS_DEFAULT_REGION=us-east-1
cd "$(dirname "$0")/.."
BUCKET=bjj-flowroll-static
DOMAIN=flowroll.cachemeifyoucan.dev
ZONE=cachemeifyoucan.dev
DIST_DIR=dist
REGION=us-east-1
STACK=bjj-flowroll

a() { aws "$@" --profile bjj --region "$REGION"; }

# [1/4] Stack + certificate health check (the stack is bookkeeping only —
# it owns no updatable resources in this account; see header).
echo "[1/4] Checking stack $STACK and certificate"
DIST_ID=$(a cloudformation describe-stacks --stack-name "$STACK" \
  --query "Stacks[0].Outputs[?OutputKey=='DistributionId'].OutputValue" --output text 2>/dev/null || true)
if [ -z "${DIST_ID:-}" ] || [ "$DIST_ID" = "None" ]; then
  echo "ERROR: stack $STACK has no DistributionId output." >&2
  echo "cloudformation:CreateStack is denied by the account permissions boundary," >&2
  echo "so the stack cannot be (re)created from here — provision it manually" >&2
  echo "from the AWS console using infra/template.yaml, then rerun." >&2
  exit 1
fi
CERT_ARN=$(a cloudfront get-distribution-config --id "$DIST_ID" \
  --query "DistributionConfig.ViewerCertificate.ACMCertificateArn" --output text 2>/dev/null || true)
if [ -z "${CERT_ARN:-}" ] || [ "$CERT_ARN" = "None" ]; then
  echo "ERROR: distribution $DIST_ID has no ACM certificate attached." >&2
  exit 1
fi
CERT_STATUS=$(a acm describe-certificate --certificate-arn "$CERT_ARN" \
  --query "Certificate.Status" --output text)
[ "$CERT_STATUS" = "ISSUED" ] || { echo "ERROR: certificate $CERT_ARN is $CERT_STATUS (need ISSUED)." >&2; exit 1; }
echo "  stack ok, cert $CERT_ARN is ISSUED"
echo

# [2/4] S3 sync
echo "[2/4] Syncing $DIST_DIR/ -> s3://$BUCKET"
test -f "$DIST_DIR/index.html" || { echo "$DIST_DIR/index.html missing — run: npm run build (in web/)" >&2; exit 1; }
aws s3 sync "$DIST_DIR" "s3://$BUCKET" --delete --profile bjj
echo

# [3/4] Reconcile the physical bucket + distribution to the canonical config.
# Canonical dist fields (plain S3 origin, no-viewer origin request policy,
# cache policy, 404+403 -> /index.html SPA rewrites) live in
# infra/dist-canonical.json; this step forces them via the S3/CloudFront
# APIs. Idempotent: a no-op when the physical state already matches.
echo "[3/4] Reconciling bucket + distribution $DIST_ID to the canonical config"

# Bucket: public-read (GetObject for "*") so the plain origin fetches
# anonymously; PAB fully off so the policy applies. The stack's stored
# (OAI-only) bucket state can never be applied here — see header.
a s3api put-public-access-block --bucket "$BUCKET" \
  --public-access-block-configuration \
  "BlockPublicAcls=false,IgnorePublicAcls=false,BlockPublicPolicy=false,RestrictPublicBuckets=false"
cat > /tmp/flowroll_bucket_policy.json <<JSON
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Sid": "PublicReadOnly",
      "Effect": "Allow",
      "Principal": "*",
      "Action": "s3:GetObject",
      "Resource": "arn:aws:s3:::$BUCKET/*"
    }
  ]
}
JSON
a s3api put-bucket-policy --bucket "$BUCKET" --policy file:///tmp/flowroll_bucket_policy.json
echo "  bucket: public-read GetObject policy applied"

# Distribution: no-viewer origin request policy (forward no viewer headers —
# the origin Host defaults to the S3 bucket domain, which is what S3 needs).
cat > /tmp/flowroll_noviewer_policy.json <<'JSON'
{
  "Name": "flowroll-s3-noviewer",
  "Comment": "FlowRoll plain S3 origin: forward no viewer headers/cookies/query-string cache keys",
  "HeadersConfig": {"HeaderBehavior": "none"},
  "CookiesConfig": {"CookieBehavior": "none"},
  "QueryStringsConfig": {"QueryStringBehavior": "none"}
}
JSON
POLICY_ID=$(a cloudfront list-origin-request-policies \
  --query "OriginRequestPolicyList.Items[?OriginRequestPolicy.OriginRequestPolicyConfig.Name=='flowroll-s3-noviewer'].OriginRequestPolicy.Id | [0]" --output text)
if [ -z "$POLICY_ID" ] || [ "$POLICY_ID" = "None" ]; then
  echo "  Creating no-viewer origin request policy"
  POLICY_ID=$(a cloudfront create-origin-request-policy \
    --origin-request-policy-config file:///tmp/flowroll_noviewer_policy.json \
    --query 'OriginRequestPolicy.Id' --output text)
fi
echo "  no-viewer policy: $POLICY_ID"

CANON="$(cd "$(dirname "$0")" && pwd)/dist-canonical.json"
test -f "$CANON" || { echo "dist-canonical.json missing at $CANON" >&2; exit 1; }
python3 - "$DIST_ID" "$POLICY_ID" "$CANON" <<'PY'
import json, subprocess, sys, copy, time
DID, POLICY, CANON = sys.argv[1], sys.argv[2], sys.argv[3]
canon = json.load(open(CANON))
def sh(*a):
    return subprocess.check_output(["aws", "cloudfront", *a], text=True).strip()

cur = json.loads(sh("get-distribution-config", "--id", DID,
                    "--query", "DistributionConfig", "--output", "json"))
orig = copy.deepcopy(cur)

# Origin: if it is an S3 (OAI) origin, flip it to the canonical plain origin.
# This is the one transition this account's CloudFormation cannot make.
items = cur["Origins"]["Items"]
if "S3OriginConfig" in items[0]:
    items[0] = copy.deepcopy(canon["origin"])

# Default cache behavior: canonical no-viewer origin request policy + cache policy.
dcb = cur["DefaultCacheBehavior"]
dcb["OriginRequestPolicyId"] = POLICY
dcb["CachePolicyId"] = canon["cachePolicyId"]
dcb.pop("ForwardedValues", None)

# SPA rewrites: canonical custom error responses (404 + 403 -> /index.html).
ces = sorted(copy.deepcopy(canon["customErrorResponses"]), key=lambda e: e["ErrorCode"])
cur["CustomErrorResponses"] = {"Quantity": len(ces), "Items": ces}

def norm(c):
    c = copy.deepcopy(c)
    c.setdefault("CustomErrorResponses", {}).setdefault("Items", []).sort(key=lambda e: e["ErrorCode"])
    return json.dumps(c, sort_keys=True)

if norm(orig) == norm(cur):
    print("  distribution already matches the canonical config — no change.")
else:
    etag = sh("get-distribution", "--id", DID, "--query", "ETag", "--output", "text").strip()
    with open("/tmp/flowroll_dist_reconcile.json", "w") as f:
        f.write(json.dumps(cur))
    subprocess.check_call([
        "aws", "cloudfront", "update-distribution", "--id", DID,
        "--distribution-config", "file:///tmp/flowroll_dist_reconcile.json",
        "--if-match", etag,
    ])
    print("  distribution updated to the canonical config; waiting for Deployed")
    st = None
    for _ in range(60):
        st = sh("get-distribution", "--id", DID, "--query", "Distribution.Status", "--output", "text")
        if st == "Deployed":
            break
        time.sleep(10)
    if st != "Deployed":
        raise SystemExit(f"ERROR: distribution not Deployed after waiting (status={st})")
PY
echo

# [4/4] Invalidate
echo "[4/4] Invalidating CloudFront cache"
INVAL=$(a cloudfront create-invalidation --distribution-id "$DIST_ID" \
  --paths "/*" --query 'Invalidation.Id' --output text)
for _ in $(seq 1 30); do
  status=$(a cloudfront get-invalidation --distribution-id "$DIST_ID" \
    --id "$INVAL" --query 'Invalidation.Status' --output text)
  [ "$status" = "Completed" ] && break
  sleep 10
done

echo
echo "Done."
echo "  https://$DOMAIN/"
echo "  (distribution $DIST_ID, bucket s3://$BUCKET, stack $STACK = bookkeeping only)"
