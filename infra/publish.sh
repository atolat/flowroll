#!/usr/bin/env bash
# FlowRoll M0 re-publish: S3 sync dist/ + CloudFront invalidation (no stack work).
# The one-shot stack+cert deploy is infra/deploy.sh. This is the everyday command.
# Usage: ./infra/publish.sh [stack-name]     (AWS profile: bjj)
set -euo pipefail
cd "$(dirname "$0")/.."

PROFILE="${AWS_PROFILE:-bjj}"
STACK="${1:-bjj-flowroll}"

out() { # stack output by key
  aws --profile "$PROFILE" cloudformation describe-stacks --stack-name "$STACK" \
    --query "Stacks[0].Outputs[?OutputKey=='$1'].OutputValue" --output text
}

BUCKET="$(out SiteBucket)"
DIST_ID="$(out DistributionId)"
[ -n "$BUCKET" ]  || { echo "stack $STACK has no SiteBucket output — run infra/deploy.sh first" >&2; exit 1; }
[ -n "$DIST_ID" ] || { echo "stack $STACK has no DistributionId output — run infra/deploy.sh first" >&2; exit 1; }

echo "==> sync dist/ -> s3://$BUCKET/"
test -f dist/index.html || { echo "dist/index.html missing — run: npm run build (in web/)" >&2; exit 1; }
aws --profile "$PROFILE" s3 sync dist/ "s3://$BUCKET/" --delete \
  --cache-control "max-age=300"

echo "==> invalidate $DIST_ID (/*)"
aws --profile "$PROFILE" cloudfront create-invalidation \
  --distribution-id "$DIST_ID" --paths '/*' >/dev/null

echo "Done."
