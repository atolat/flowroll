#!/usr/bin/env bash
# FlowRoll M0 destroy: delete the whole stack (DNS record, WAF, distribution,
# cert, buckets). Takes several minutes. Usage: ./infra/destroy.sh [stack-name]
set -euo pipefail
cd "$(dirname "$0")/.."

PROFILE="${AWS_PROFILE:-bjj}"
STACK="${1:-bjj-flowroll}"

read -r -p "Delete stack '$STACK' (incl. s3 bucket contents + DNS record)? [yes/N] " ans
[ "$ans" = "yes" ] || { echo "aborted"; exit 1; }

aws --profile "$PROFILE" cloudformation delete-stack --stack-name "$STACK"
echo "deleting (several minutes — CFN tears down Route53 alias, WAF, distribution, cert, buckets)..."
aws --profile "$PROFILE" cloudformation wait stack-delete-complete --stack-name "$STACK"
echo "stack deleted"
