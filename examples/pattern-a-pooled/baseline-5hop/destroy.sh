#!/usr/bin/env bash
# Clean teardown for Part 2 Baseline (5-Hop Governance Baseline)
set -euo pipefail
export PATH="${HOME}/.local/bin:${PATH}"

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
# shellcheck source=../../_lib/prompt.sh
source "${SCRIPT_DIR}/../../_lib/prompt.sh"
cymbal_ensure_gcloud_account
cymbal_ensure_project_id
REGION="${REGION:-us-central1}"
cymbal_confirm_destroy
export GOOGLE_OAUTH_ACCESS_TOKEN="${GOOGLE_OAUTH_ACCESS_TOKEN:-$(gcloud auth print-access-token 2>/dev/null || true)}"

echo "==> Destroying Part 2 Baseline (5-Hop) Terraform resources in project ${PROJECT_ID}..."
terraform -chdir="${SCRIPT_DIR}/terraform" destroy -auto-approve -input=false \
  -var="project_id=${PROJECT_ID}" \
  -var="region=${REGION}" \
  -var="image_uri=placeholder"
echo "✅ Part 2 Baseline (5-Hop) Terraform teardown complete."
echo "   Note: Cloud KMS key versions enter DESTROY_SCHEDULED (default 30 days) and remain billed until DESTROYED."
