#!/usr/bin/env bash
# Zero-modification 1-command deployment for Part 1 (Pattern A High-Density Pooled)
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ID="${PROJECT_ID:-$(gcloud config get-value project 2>/dev/null || true)}"
REGION="${REGION:-us-central1}"
AR_REPO="${AR_REPO:-cymbal-ge-examples}"
ENABLE_LIVE_GEMINI="${ENABLE_LIVE_GEMINI:-0}"
ENABLE_MONITORING_ALERTS="${ENABLE_MONITORING_ALERTS:-0}"
ALERT_NOTIFICATION_EMAIL="${ALERT_NOTIFICATION_EMAIL:-}"
STRICT_JWT_TENANT_BINDING="${STRICT_JWT_TENANT_BINDING:-0}"
TF_STATE_BUCKET="${TF_STATE_BUCKET:-}"
TF_VARS_FILE="${TF_VARS_FILE:-}"

if [[ -z "${PROJECT_ID}" || "${PROJECT_ID}" == "(unset)" ]]; then
  echo "ERROR: No active GCP project found. Run: gcloud config set project <YOUR_PROJECT_ID>" >&2
  exit 1
fi

ACTIVE_ACCOUNT="$(gcloud config get-value account 2>/dev/null || true)"
if [[ -z "${ACTIVE_ACCOUNT}" || "${ACTIVE_ACCOUNT}" == "(unset)" ]]; then
  echo "ERROR: No active gcloud account found. Run: gcloud auth login" >&2
  exit 1
fi

BILLING_STATE="$(gcloud beta billing projects describe "${PROJECT_ID}" --format='value(billingEnabled)' 2>/dev/null || true)"
if [[ "${BILLING_STATE}" == "False" ]]; then
  echo "ERROR: Billing is disabled on project '${PROJECT_ID}'. Link a billing account before deploying." >&2
  exit 1
fi

echo "==> [Part 1 / Pattern A] Deploying Pattern A High-Density Pooled Architecture"
echo "    Project : ${PROJECT_ID}"
echo "    Region  : ${REGION}"
echo "    Account : ${ACTIVE_ACCOUNT}"

echo "==> [1/5] Enabling required APIs (BigQuery, Firestore, Cloud Run, Artifact Registry, Cloud Build)..."
API_LIST=(
  artifactregistry.googleapis.com
  bigquery.googleapis.com
  cloudbuild.googleapis.com
  firestore.googleapis.com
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

echo "==> [2/5] Ensuring Artifact Registry repository '${AR_REPO}' exists..."
if ! gcloud artifacts repositories describe "${AR_REPO}" --location="${REGION}" --project="${PROJECT_ID}" >/dev/null 2>&1; then
  gcloud artifacts repositories create "${AR_REPO}" \
    --repository-format=docker \
    --location="${REGION}" \
    --description="Multi-Tenant Agentic AI runnable blog examples" \
    --project="${PROJECT_ID}" --quiet
fi

IMAGE_TAG="$(date +%Y%m%d%H%M%S)"
IMAGE_URI="${REGION}-docker.pkg.dev/${PROJECT_ID}/${AR_REPO}/blog-02-pooled:${IMAGE_TAG}"

echo "==> [3/5] Building container image: ${IMAGE_URI}"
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
    prefix = "ge-blogs/pattern-a-pooled"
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
)
[[ "${ENABLE_LIVE_GEMINI}" == "1" || "${ENABLE_LIVE_GEMINI}" == "true" ]] && TF_APPLY_ARGS+=(-var="enable_live_gemini=true")
[[ "${ENABLE_MONITORING_ALERTS}" == "1" || "${ENABLE_MONITORING_ALERTS}" == "true" ]] && TF_APPLY_ARGS+=(-var="enable_monitoring_alerts=true")
[[ -n "${ALERT_NOTIFICATION_EMAIL}" ]] && TF_APPLY_ARGS+=(-var="alert_notification_email=${ALERT_NOTIFICATION_EMAIL}")
[[ "${STRICT_JWT_TENANT_BINDING}" == "1" || "${STRICT_JWT_TENANT_BINDING}" == "true" ]] && TF_APPLY_ARGS+=(-var="strict_jwt_tenant_binding=true")
[[ -n "${TF_VARS_FILE}" ]] && TF_APPLY_ARGS+=(-var-file="${TF_VARS_FILE}")

echo "==> [4/5] Applying Terraform stack..."
terraform -chdir="${SCRIPT_DIR}/terraform" init "${TF_INIT_FLAGS[@]}"
terraform -chdir="${SCRIPT_DIR}/terraform" apply "${TF_APPLY_ARGS[@]}"

BQ_DATASET="$(terraform -chdir="${SCRIPT_DIR}/terraform" output -raw bq_dataset)"
BQ_TABLE="$(terraform -chdir="${SCRIPT_DIR}/terraform" output -raw bq_table)"
SERVICE_URL="$(terraform -chdir="${SCRIPT_DIR}/terraform" output -raw service_url)"

echo "==> [5/5] Seeding 7 realistic multi-tenant rows across 4 competing tenants into ${BQ_DATASET}.${BQ_TABLE}..."
bq query --project_id="${PROJECT_ID}" --use_legacy_sql=false --nouse_cache \
  "TRUNCATE TABLE \`${PROJECT_ID}.${BQ_DATASET}.${BQ_TABLE}\`;
   INSERT INTO \`${PROJECT_ID}.${BQ_DATASET}.${BQ_TABLE}\` (entity_id, tenant_id, domain, record_summary, classification) VALUES
     ('ENT-FV-1001', 'finvault', 'Banking', 'OCC Tier-1 Wire Liquidity Ledger', 'CONFIDENTIAL'),
     ('ENT-FV-1003', 'finvault', 'Banking', 'Fedwire Settlement Audit Batch', 'CONFIDENTIAL'),
     ('ENT-GL-2001', 'globex', 'Manufacturing', 'EU Plant Telemetry Sensor Feed', 'INTERNAL'),
     ('ENT-GL-2002', 'globex', 'Manufacturing', 'Supply Chain SLA Escalations', 'INTERNAL'),
     ('ENT-MC-3001', 'medcore', 'Healthcare', 'HIPAA Oncology Trial Cohort Metadata', 'RESTRICTED_PHI'),
     ('ENT-RS-4001', 'retailstream', 'Retail', 'POS Checkout Conversion Latency Log', 'INTERNAL'),
     ('ENT-RS-4002', 'retailstream', 'Retail', 'Inventory Replenishment Forecast', 'INTERNAL');" </dev/null

for svc in $(gcloud run services list --project="${PROJECT_ID}" --region="${REGION}" --format="value(metadata.name)" 2>/dev/null | grep -E '^cymbal-ws2-' || true); do
  gcloud run services add-iam-policy-binding "${svc}" \
    --project="${PROJECT_ID}" --region="${REGION}" \
    --member="${CALLER_MEMBER}" --role="roles/run.invoker" --quiet >/dev/null 2>&1 || true
done

echo "==> Waiting for Cloud Run & Firestore SA IAM propagation on ${SERVICE_URL}/health..."
ID_TOKEN="$(gcloud auth print-identity-token 2>/dev/null || true)"
if [[ -n "${ID_TOKEN}" ]]; then
  for _i in $(seq 1 12); do
    HC="$(curl -sS -o /dev/null -w "%{http_code}" -H "X-Serverless-Authorization: Bearer ${ID_TOKEN}" -H "Authorization: Bearer ${ID_TOKEN}" "${SERVICE_URL}/health" || echo 000)"
    [[ "${HC}" == "200" ]] && break
    sleep 3
  done
  sleep 12
fi

echo ""
echo "✅ Part 1 (Pattern A Pooled) deployed and seeded! Run ./verify.sh (or python3 -B ../../scripts/eval_live_deployment.py --stack pattern-a-pooled) to verify live."
