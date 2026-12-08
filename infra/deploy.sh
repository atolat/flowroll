#!/usr/bin/env bash
# FlowRoll M0 deploy: CloudFormation stack -> cert validation -> S3 sync -> invalidation.
# Usage: ./infra/deploy.sh [stack-name]     (AWS profile: bjj)
set -euo pipefail
cd "$(dirname "$0")/.."

PROFILE="${AWS_PROFILE:-bjj}"
STACK="${1:-bjj-flowroll}"
DOMAIN="flowroll.cachemeifyoucan.dev"
ZONE="cachemeifyoucan.dev"
PY=python3

out() { # stack output by key
  aws --profile "$PROFILE" cloudformation describe-stacks --stack-name "$STACK" \
    --query "Stacks[0].Outputs[?OutputKey=='$1'].OutputValue" --output text
}

echo "==> 1/4 stack: $STACK (template infra/bjj-flowroll.yaml)"
aws --profile "$PROFILE" cloudformation deploy \
  --template-file infra/bbj-flowroll.yaml 2>/dev/null \
  || aws --profile "$PROFILE" cloudformation deploy \
    --template-file infra/bbj-flowroll.yaml \
    --stack-name "$STACK" \
    --parameter-overrides DomainName="$DOMAIN" HostedZoneName="$ZONE" \
    --tags project=bjj \
    --capabilities CAPABILITY_NAMED_IAM \
    --no-fail-on-empty-changeset

CERT_ARN="$(out CertificateArn)"
BUCKET="$(out SiteBucket)"
DIST_ID="$(out DistributionId)"
echo "    bucket=$BUCKET dist=$DIST_ID"

echo "==> 2/4 certificate: $CERT_ARN"
status="$(aws --profile "$PROFILE" acm describe-certificate \
  --certificate-arn "$CERT_ARN" --query 'Certificate.ValidationStatus' --output text)"
if [ "$status" = "PENDING" ]; then
  zone_id="$(aws --profile "$PROFILE" route53 list-hosted-zones \
    --query "HostedZones[?Name=='${ZONE}.'].Id" --output text)"
  zone_id="${zone_id#/hostedzone/}"
  echo "    PENDING — adding DNS validation records to zone $zone_id"
  aws --profile "$PROFILE" acm describe-certificate --certificate-arn "$CERT_ARN" \
    --query 'Certificate.DomainValidationOptions' --output json \
    | "$PY" -c "
import json, sys
opts = json.load(sys.stdin)
changes = []
for o in opts:
    rr = o['ResourceRecord']
    changes.append({
        'Action': 'UPSERT',
        'ResourceRecordSet': {
            'Name': rr['Name'], 'Type': rr['Type'], 'TTL': 300,
            'ResourceRecords': [{'Value': rr['Value']}],
        },
    })
print(json.dumps({'Changes': changes}))
" > /tmp/fr-acm-changes.json
  aws --profile "$PROFILE" route53 change-resource-record-sets \
    --hosted-zone-id "$zone_id" --change-batch file:///tmp/fr-acm-changes.json >/dev/null
  echo "    records upserted; waiting for validation (up to ~10 min)..."
  for i in $(seq 1 30); do
    status="$(aws --profile "$PROFILE" acm describe-certificate \
      --certificate-arn "$CERT_ARN" --query 'Certificate.ValidationStatus' --output text)"
    [ "$status" = "ISSUED" ] && break
    sleep 20
  done
fi
if [ "$status" != "ISSUED" ]; then
  echo "    certificate not issued yet (status=$status) — rerun later or check" \
       "validation records in the Route53 console." >&2
  exit 1
fi
echo "    ISSUED"

echo "==> 3/4 sync dist/ -> s3://$BUCKET/"
test -f dist/index.html || { echo "dist/index.html missing — run: npm run build (in web/)" >&2; exit 1; }
aws --profile "$PROFILE" s3 sync dist/ "s3://$BUCKET/" --delete \
  --cache-control "max-age=300"

echo "==> 4/4 invalidate $DIST_ID (/*)"
aws --profile "$PROFILE" cloudfront create-invalidation \
  --distribution-id "$DIST_ID" --paths '/*' >/dev/null

echo
echo "Done. https://$DOMAIN/ (first hit is a cold origin fetch; then edge-cached)"
