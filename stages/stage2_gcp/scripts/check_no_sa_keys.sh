#!/usr/bin/env bash
# Pass: no user-managed keys exist for the service accounts used by this sample.
set -euo pipefail
: "${PROJECT_ID:?}"
fail=0
for sa in $(gcloud iam service-accounts list --project "$PROJECT_ID" --filter="email:${PREFIX:-lab-a07}-" --format='value(email)'); do
  n=$(gcloud iam service-accounts keys list --iam-account "$sa" --managed-by=user --format='value(name)' | wc -l)
  if [ "$n" -gt 0 ]; then echo "FAIL: $sa has $n user-managed key(s)"; fail=1; fi
done
[ "$fail" -eq 0 ] && echo "PASS: no user-managed service account keys"
exit "$fail"
