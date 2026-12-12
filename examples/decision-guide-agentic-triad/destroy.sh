#!/usr/bin/env bash
# Clean teardown for Part 4 (Decision Guide — Agentic Triad)
set -euo pipefail
export PATH="${HOME}/.local/bin:${PATH}"
export GOOGLE_OAUTH_ACCESS_TOKEN="${GOOGLE_OAUTH_ACCESS_TOKEN:-$(gcloud auth print-access-token 2>/dev/null || true)}"

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ID="${PROJECT_ID:-$(gcloud config get-value project 2>/dev/null || true)}"
REGION="${REGION:-us-central1}"

echo "==> Destroying Part 4 (Decision Guide — Agentic Triad) Terraform resources in project ${PROJECT_ID}..."
terraform -chdir="${SCRIPT_DIR}/terraform" destroy -auto-approve -input=false \
  -var="project_id=${PROJECT_ID}" \
  -var="region=${REGION}" \
  -var="image_uri=placeholder"
echo "✅ Part 4 (Decision Guide — Agentic Triad) teardown complete."
