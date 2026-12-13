#!/usr/bin/env bash
set -euo pipefail

cd "$(dirname "$0")"

ACCOUNT_ID=$(aws sts get-caller-identity --query Account --output text)
BUCKET="skinsight-samples-${ACCOUNT_ID}"
POLICY_FILE=$(mktemp)

aws s3api head-bucket --bucket "$BUCKET" 2>/dev/null || aws s3api create-bucket --bucket "$BUCKET" --region us-east-1

aws s3api put-public-access-block --bucket "$BUCKET" --public-access-block-configuration \
  BlockPublicAcls=true,IgnorePublicAcls=true,BlockPublicPolicy=false,RestrictPublicBuckets=false

cat > "$POLICY_FILE" <<POLICY
{
  "Version": "2012-10-17",
  "Statement": [{
    "Effect": "Allow",
    "Principal": "*",
    "Action": "s3:GetObject",
    "Resource": "arn:aws:s3:::${BUCKET}/skinsight-samples.zip"
  }]
}
POLICY
aws s3api put-bucket-policy --bucket "$BUCKET" --policy "file://${POLICY_FILE}"
rm -f "$POLICY_FILE"

rm -f skinsight-samples.zip
zip -rq skinsight-samples.zip skinsight-samples
aws s3 cp skinsight-samples.zip "s3://${BUCKET}/skinsight-samples.zip" \
  --content-type application/zip \
  --content-disposition 'attachment; filename="skinsight-samples.zip"'
rm -f skinsight-samples.zip

echo "Download link: https://${BUCKET}.s3.us-east-1.amazonaws.com/skinsight-samples.zip"
