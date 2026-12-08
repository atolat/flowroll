#!/usr/bin/env bash
# FlowRoll M0 deploy: ACM cert (API) -> CFN stack -> S3 sync -> invalidation.
# The cert is provisioned OUTSIDE the stack because AWS::ACM::Certificate is not
# available to CloudFormation in this account/region (us-east-1). The stack
# takes the cert ARN as a required parameter.
# Usage: ./infra/deploy.sh [stack-name]     (AWS profile: bjj)
set -euo pipefail
cd "$(dirname "$0")/.."

PROFILE="${AWS_PROFILE:-bjj}"
STACK="${1:-bjj-flowroll}"
DOMAIN="flowroll.cachemeifyoucan.dev"
ZONE="cachemeifyoucan.dev"
PY=python3

# thin wrapper so every call uses the right profile
a() { aws --profile "$PROFILE" "$@"; }

out() { # stack output by key
  a cloudformation describe-stacks --stack-name "$STACK" \
    --query "Stacks[0].Outputs[?OutputKey=='$1'].OutputValue" --output text
}

# ---- 1/4 certificate (idempotent: request-certificate returns an existing one) ----
echo "==> 1/4 certificate for $DOMAIN"
CERT_ARN="$(a acm request-certificate \
  --domain-name "$DOMAIN" \
  --validation-method DNS \
  --tags Key=project,Value=bjj \
  --query 'CertificateArn' --output text)"
echo "    arn=$CERT_ARN"

status="$(a acm describe-certificate --certificate-arn "$CERT_ARN" \
  --query 'Certificate.Status' --output text)"
if [ "$status" != "ISSUED" ]; then
  a acm describe-certificate --certificate-arn "$CERT_ARN" \
    --query 'Certificate.DomainValidationOptions' --output json \
    | "$PY" -c "
import json, sys
opts = json.load(sys.stdin)
changes = []
for o in opts:
    rr = o.get('ResourceRecord')
    if not rr:
        continue  # already satisfied by existing DNS records from a sibling cert
    changes.append({
        'Action': 'UPSERT',
        'ResourceRecordSet': {
            'Name': rr['Name'], 'Type': rr['Type'], 'TTL': 300,
            'ResourceRecords': [{'Value': rr['Value']}],
        },
    })
print(json.dumps({'Changes': changes}))
" > /tmp/fr-acm-changes.json
  n_changes="$( "$PY" -c "import json;print(len(json.load(open('/tmp/fr-acm-changes.json'))['Changes']))")"
  if [ "$n_changes" -gt 0 ]; then
    zone_id="$(a route53 list-hosted-zones \
      --query "HostedZones[?Name=='${ZONE}.'].Id" --output text)"
    zone_id="${zone_id#/hostedzone/}"
    echo "    PENDING — adding $n_changes DNS validation record(s) to zone $zone_id"
    a route53 change-resource-record-sets \
      --hosted-zone-id "$zone_id" --change-batch file:///tmp/fr-acm-changes.json >/dev/null
    echo "    records upserted; waiting for validation (up to ~10 min)..."
  else
    echo "    no new DNS records needed (validation already satisfied); waiting for issuance..."
  fi
  for i in $(seq 1 30); do
    status="$(a acm describe-certificate --certificate-arn "$CERT_ARN" \
      --query 'Certificate.Status' --output text)"
    [ "$status" = "ISSUED" ] && break
    sleep 20
  done
fi
[ "$status" = "ISSUED" ] || { echo "certificate not issued (status=$status)" >&2; exit 1; }
echo "    ISSUED"

# ---- 2/4 CloudFormation stack ----
echo "==> 2/4 stack: $STACK (template infra/template.yaml)"
a cloudformation deploy \
  --template-file infra/template.yaml \
  --stack-name "$STACK" \
  --parameter-overrides \
    DomainName="$DOMAIN" \
    HostedZoneName="$ZONE" \
    CertificateArn="$CERT_ARN" \
  --tags project=bjj \
  --no-fail-on-empty-changeset
BUCKET="$(out SiteBucket)"
DIST_ID="$(out DistributionId)"
echo "    bucket=$BUCKET dist=$DIST_ID"

# ---- 3/4 sync site ----
echo "==> 3/4 sync dist/ -> s3://$BUCKET/"
test -f dist/index.html || { echo "dist/index.html missing — run: make build" >&2; exit 1; }
a s3 sync dist/ "s3://$BUCKET/" --delete --cache-control "max-age=300"

# ---- 4/4 invalidate ----
echo "==> 4/4 invalidate $DIST_ID (/*)"
a cloudfront create-invalidation --distribution-id "$DIST_ID" --paths '/*' >/dev/null

echo
echo "Done. https://$DOMAIN/ (first hit is a cold origin fetch; then edge-cached)"
