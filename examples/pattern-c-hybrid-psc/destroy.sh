#!/usr/bin/env bash
# Clean teardown for Part 3 (Pattern C — Dynamic Hybrid)
set -euo pipefail
export PATH="${HOME}/.local/bin:${PATH}"

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
# shellcheck source=../_lib/prompt.sh
source "${SCRIPT_DIR}/../_lib/prompt.sh"
cymbal_ensure_gcloud_account
cymbal_ensure_project_id
SPOKE_PROJECT_ID="${SPOKE_PROJECT_ID:-}"
REGION="${REGION:-us-central1}"
TF_VARS_FILE="${TF_VARS_FILE:-}"
cymbal_resolve_tfvars_file "${SCRIPT_DIR}"
cymbal_confirm_destroy
export GOOGLE_OAUTH_ACCESS_TOKEN="${GOOGLE_OAUTH_ACCESS_TOKEN:-$(gcloud auth print-access-token 2>/dev/null || true)}"

TF_DESTROY_ARGS=(
  -auto-approve
  -input=false
  -var="project_id=${PROJECT_ID}"
  -var="spoke_project_id=${SPOKE_PROJECT_ID}"
  -var="region=${REGION}"
  -var="image_uri=placeholder"
)
[[ -n "${KMS_PROTECTION_LEVEL:-}" ]] && TF_DESTROY_ARGS+=(-var="kms_protection_level=${KMS_PROTECTION_LEVEL}")
[[ -n "${TF_VARS_FILE}" ]] && TF_DESTROY_ARGS+=(-var-file="${TF_VARS_FILE}")

echo "==> Destroying Part 3 (Pattern C) Terraform resources in project ${PROJECT_ID}..."
terraform -chdir="${SCRIPT_DIR}/terraform" destroy "${TF_DESTROY_ARGS[@]}"
echo "✅ Part 3 (Pattern C) Terraform teardown complete."
echo "   Note: Cloud KMS key versions enter DESTROY_SCHEDULED (default 30 days) and remain billed until DESTROYED."
echo "   Note: Shared Artifact Registry repo '${AR_REPO:-cymbal-ge-examples}' and enabled APIs are kept; delete the repo manually if unused:"
echo "         gcloud artifacts repositories delete ${AR_REPO:-cymbal-ge-examples} --location=${REGION} --project=${PROJECT_ID}"
