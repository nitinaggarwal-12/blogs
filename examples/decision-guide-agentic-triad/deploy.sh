#!/usr/bin/env bash
# Zero-modification 1-interactive-command deployment for Companion Guide (Decision Guide — Agentic Triad A2A + KMS ES256 + MCP + Zero-PII FinOps)
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
# shellcheck source=../_lib/prompt.sh
source "${SCRIPT_DIR}/../_lib/prompt.sh"
cymbal_ensure_gcloud_account
cymbal_ensure_project_id
cymbal_check_billing
cymbal_prompt_deploy_options 1 0 1
cymbal_resolve_tfvars_file "${SCRIPT_DIR}"

echo "==> [Companion / Decision Guide] Deploying Agentic Triad (A2A Orchestrator -> Specialist -> MCP Gateway + KMS ES256 + BQ FinOps)"
echo "    Project : ${PROJECT_ID}"
echo "    Region  : ${REGION}"
echo "    Account : ${ACTIVE_ACCOUNT}"
echo "    Mode    : strict_jwt=${STRICT_JWT_TENANT_BINDING} kms=${KMS_PROTECTION_LEVEL} gemini=${ENABLE_LIVE_GEMINI} alerts=${ENABLE_MONITORING_ALERTS}"
cymbal_confirm_deploy

echo "==> [1/4] Enabling required APIs (Cloud Run, Cloud KMS, BigQuery, Artifact Registry, Cloud Build, IAM)..."
API_LIST=(
  artifactregistry.googleapis.com
  bigquery.googleapis.com
  cloudbuild.googleapis.com
  cloudkms.googleapis.com
  cloudresourcemanager.googleapis.com
  iam.googleapis.com
  run.googleapis.com
  serviceusage.googleapis.com
  storage.googleapis.com
)
[[ "${ENABLE_LIVE_GEMINI}" == "1" || "${ENABLE_LIVE_GEMINI}" == "true" ]] && API_LIST+=(aiplatform.googleapis.com)
[[ "${ENABLE_MONITORING_ALERTS}" == "1" || "${ENABLE_MONITORING_ALERTS}" == "true" ]] && API_LIST+=(monitoring.googleapis.com)
[[ "${STRICT_JWT_TENANT_BINDING}" == "1" || "${STRICT_JWT_TENANT_BINDING}" == "true" ]] && API_LIST+=(iamcredentials.googleapis.com)
gcloud services enable "${API_LIST[@]}" --project="${PROJECT_ID}" --quiet

echo "==> [2/4] Ensuring Artifact Registry repository '${AR_REPO}' exists..."
if ! gcloud artifacts repositories describe "${AR_REPO}" --location="${REGION}" --project="${PROJECT_ID}" >/dev/null 2>&1; then
  gcloud artifacts repositories create "${AR_REPO}" \
    --repository-format=docker \
    --location="${REGION}" \
    --description="Multi-Tenant Agentic AI runnable blog examples" \
    --project="${PROJECT_ID}" --quiet
fi

IMAGE_TAG="$(date +%Y%m%d%H%M%S)"
IMAGE_URI="${REGION}-docker.pkg.dev/${PROJECT_ID}/${AR_REPO}/decision-guide-agentic-triad:${IMAGE_TAG}"

echo "==> [3/4] Building Agentic Triad container image: ${IMAGE_URI}"
if ! gcloud builds submit "${SCRIPT_DIR}/app" --tag="${IMAGE_URI}" --project="${PROJECT_ID}" --quiet; then
  if command -v docker >/dev/null 2>&1; then
    echo "    Cloud Build unavailable; building and pushing directly to Artifact Registry via Docker..."
    gcloud auth configure-docker "${REGION}-docker.pkg.dev" --quiet
    docker build --platform linux/amd64 -t "${IMAGE_URI}" "${SCRIPT_DIR}/app"
    docker push "${IMAGE_URI}"
  else
    echo "    Retrying Cloud Build once after API propagation (10s)..."
    sleep 10
    gcloud builds submit "${SCRIPT_DIR}/app" --tag="${IMAGE_URI}" --project="${PROJECT_ID}" --quiet
  fi
fi

export PATH="${HOME}/.local/bin:${PATH}"
export TF_PLUGIN_CACHE_DIR="${TF_PLUGIN_CACHE_DIR:-${HOME}/.cache/tf-plugin-cache}"
mkdir -p "${TF_PLUGIN_CACHE_DIR}"

if ! terraform version 2>/dev/null | grep -q '^Terraform v'; then
  echo "==> Installing official Terraform 1.9.8 into ${HOME}/.local/bin (Cloud Shell ships a stub)..."
  mkdir -p "${HOME}/.local/bin"
  ARCH="$(uname -m)"
  if [[ "${ARCH}" == "aarch64" || "${ARCH}" == "arm64" ]]; then
    TF_ARCH="arm64"
    TF_SHA="f85868798834558239f6148834884008f2722548f84034c9b0f62934b2d73ebb"
  else
    TF_ARCH="amd64"
    TF_SHA="186e0145f5e5f2eb97cbd785bc78f21bae4ef15119349f6ad4fa535b83b10df8"
  fi
  TF_ZIP="/tmp/terraform_1.9.8_linux_${TF_ARCH}.zip"
  curl -fsSL "https://releases.hashicorp.com/terraform/1.9.8/terraform_1.9.8_linux_${TF_ARCH}.zip" -o "${TF_ZIP}"
  echo "${TF_SHA}  ${TF_ZIP}" | sha256sum -c -
  unzip -qo "${TF_ZIP}" -d "${HOME}/.local/bin"
  rm -f "${TF_ZIP}"
  chmod +x "${HOME}/.local/bin/terraform"
fi

if [[ -n "${TF_STATE_BUCKET}" ]]; then
  cat > "${SCRIPT_DIR}/terraform/backend_gcs.tf" <<EOF
terraform {
  backend "gcs" {
    bucket = "${TF_STATE_BUCKET}"
    prefix = "ge-blogs/decision-guide-agentic-triad"
  }
}
EOF
  TF_INIT_FLAGS=(-reconfigure -input=false)
else
  TF_INIT_FLAGS=(-input=false)
fi

export GOOGLE_OAUTH_ACCESS_TOKEN="${GOOGLE_OAUTH_ACCESS_TOKEN:-$(gcloud auth print-access-token)}"

if [[ "${ACTIVE_ACCOUNT}" == *"gserviceaccount.com" ]]; then
  CALLER_MEMBER="serviceAccount:${ACTIVE_ACCOUNT}"
else
  CALLER_MEMBER="user:${ACTIVE_ACCOUNT}"
fi

if [[ "${ENABLE_MONITORING_ALERTS}" == "1" || "${ENABLE_MONITORING_ALERTS}" == "true" ]]; then
  if [[ -z "${ALERT_NOTIFICATION_EMAIL}" && "${ACTIVE_ACCOUNT}" != *"gserviceaccount.com" ]]; then
    ALERT_NOTIFICATION_EMAIL="${ACTIVE_ACCOUNT}"
  fi
fi

TF_APPLY_ARGS=(
  -auto-approve
  -input=false
  -var="project_id=${PROJECT_ID}"
  -var="region=${REGION}"
  -var="image_uri=${IMAGE_URI}"
  -var="operator_member=${CALLER_MEMBER}"
  -var="kms_protection_level=${KMS_PROTECTION_LEVEL}"
)
[[ "${ENABLE_LIVE_GEMINI}" == "1" || "${ENABLE_LIVE_GEMINI}" == "true" ]] && TF_APPLY_ARGS+=(-var="enable_live_gemini=true")
[[ "${ENABLE_MONITORING_ALERTS}" == "1" || "${ENABLE_MONITORING_ALERTS}" == "true" ]] && TF_APPLY_ARGS+=(-var="enable_monitoring_alerts=true")
[[ -n "${ALERT_NOTIFICATION_EMAIL}" ]] && TF_APPLY_ARGS+=(-var="alert_notification_email=${ALERT_NOTIFICATION_EMAIL}")
[[ "${STRICT_JWT_TENANT_BINDING}" == "1" || "${STRICT_JWT_TENANT_BINDING}" == "true" ]] && TF_APPLY_ARGS+=(-var="strict_jwt_tenant_binding=true")
[[ -n "${TF_VARS_FILE}" ]] && TF_APPLY_ARGS+=(-var-file="${TF_VARS_FILE}")

echo "==> [4/4] Applying Terraform stack (Cloud KMS ES256 + 3 authenticated Cloud Run services + Zero-PII BigQuery FinOps ledger)..."
terraform -chdir="${SCRIPT_DIR}/terraform" init "${TF_INIT_FLAGS[@]}"
terraform -chdir="${SCRIPT_DIR}/terraform" apply "${TF_APPLY_ARGS[@]}"

ORCH_URL="$(terraform -chdir="${SCRIPT_DIR}/terraform" output -raw orchestrator_url)"
ORCH_SVC="$(terraform -chdir="${SCRIPT_DIR}/terraform" output -raw orchestrator_service_name)"
SPEC_URL="$(terraform -chdir="${SCRIPT_DIR}/terraform" output -raw specialist_url)"
SPEC_SVC="cymbal-p4-a2a-spec-${ORCH_SVC##*-}"

# Grant the deploying operator run.invoker on Orchestrator and Specialist only (needed by
# verify.sh / eval_live_deployment.py to fetch the Specialist AgentCard); MCP Gateway stays
# restricted to Specialist SA. Revoke operator invoker on Specialist in production.
for svc in "${ORCH_SVC}" "${SPEC_SVC}"; do
  gcloud run services add-iam-policy-binding "${svc}" \
    --project="${PROJECT_ID}" --region="${REGION}" \
    --member="${CALLER_MEMBER}" --role="roles/run.invoker" --quiet >/dev/null
done

echo "==> Waiting for Cloud Run IAM propagation on Orchestrator & Specialist /health..."
ID_TOKEN="$(gcloud auth print-identity-token 2>/dev/null || true)"
if [[ -n "${ID_TOKEN}" ]]; then
  for _url in "${ORCH_URL}" "${SPEC_URL}"; do
    for _i in $(seq 1 12); do
      HC="$(curl -sS -o /dev/null -w "%{http_code}" -H "X-Serverless-Authorization: Bearer ${ID_TOKEN}" -H "Authorization: Bearer ${ID_TOKEN}" "${_url}/health" || echo 000)"
      [[ "${HC}" == "200" ]] && break
      sleep 3
    done
  done
fi

echo ""
echo "✅ Companion Guide (Decision Guide — Agentic Triad + Cloud KMS ES256) deployed! (If STRICT_JWT_TENANT_BINDING=1 was just enabled, IAM propagation typically takes ~2 min, up to 7 min.) Run ./verify.sh (or python3 -B ../../scripts/eval_live_deployment.py --stack decision-guide-agentic-triad) to verify live."
