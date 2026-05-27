#!/bin/bash

set -e

TODAY=$(date +%Y-%m-%d)

AMI_NAME="Gitlab_${TODAY}_0-0"

echo "Searching AMI: ${AMI_NAME}" >&2

AMI_ID=$(aws ec2 describe-images \
  --owners self \
  --filters "Name=name,Values=${AMI_NAME}" \
  --query 'Images | sort_by(@,&CreationDate)[-1].ImageId' \
  --output text \
  --region ap-south-1)

if [[ "$AMI_ID" == "None" || -z "$AMI_ID" ]]; then

  echo "ERROR: No AMI found" >&2
  exit 1
fi

echo "$AMI_ID"