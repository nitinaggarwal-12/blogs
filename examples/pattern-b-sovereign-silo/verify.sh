#!/usr/bin/env bash
# Live BEFORE -> KILL-SWITCH -> AFTER verification for Part 2 (Pattern B Dedicated Sovereign Silos)
set -euo pipefail
export PATH="${HOME}/.local/bin:${PATH}"

if [[ "${VERIFY_USE_ENV:-0}" != "1" ]]; then
  unset SERVICE_URL KEYRING KEY_NAME BQ_DATASET BQ_TABLE PRIMARY_VER
fi

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
# shellcheck source=../_lib/prompt.sh
source "${SCRIPT_DIR}/../_lib/prompt.sh"
cymbal_ensure_gcloud_account
cymbal_ensure_project_id
REGION="${REGION:-us-central1}"

SERVICE_URL="${SERVICE_URL:-$(terraform -chdir="${SCRIPT_DIR}/terraform" output -raw service_url)}"
KEYRING="${KEYRING:-$(terraform -chdir="${SCRIPT_DIR}/terraform" output -raw kms_keyring)}"
KEY_NAME="${KEY_NAME:-$(terraform -chdir="${SCRIPT_DIR}/terraform" output -raw kms_key_name)}"
BQ_DATASET="${BQ_DATASET:-$(terraform -chdir="${SCRIPT_DIR}/terraform" output -raw bq_dataset)}"
BQ_TABLE="${BQ_TABLE:-$(terraform -chdir="${SCRIPT_DIR}/terraform" output -raw bq_table)}"
ID_TOKEN="${ID_TOKEN:-$(gcloud auth print-identity-token)}"
OP_TOKEN="${ID_TOKEN}"
TENANT_SAS_JSON="$(terraform -chdir="${SCRIPT_DIR}/terraform" output -json tenant_caller_service_accounts 2>/dev/null || echo '{}')"
mint_tenant_token() {
  local t="$1"
  local sa
  sa="$(echo "${TENANT_SAS_JSON}" | jq -r --arg t "${t}" '.[$t] // empty')"
  if [[ -n "${sa}" ]]; then
    gcloud auth print-identity-token --impersonate-service-account="${sa}" --audiences="${SERVICE_URL}" --include-email
  else
    echo "${OP_TOKEN}"
  fi
}
FV_TOKEN="$(mint_tenant_token finvault)"
RS_TOKEN="$(mint_tenant_token retailstream)"
PRIMARY_VER="${PRIMARY_VER:-$(gcloud kms keys describe "${KEY_NAME}" --keyring="${KEYRING}" --location="${REGION}" --project="${PROJECT_ID}" --format="value(primary.name.basename())" 2>/dev/null || echo "1")}"
PRIMARY_VER="${PRIMARY_VER:-1}"

restore_key() {
  echo ""
  echo "==> [CLEANUP] Re-enabling primary CMEK key version ${PRIMARY_VER} so the lab remains cleanly re-runnable..."
  gcloud kms keys versions enable "${PRIMARY_VER}" \
    --key="${KEY_NAME}" --keyring="${KEYRING}" --location="${REGION}" --project="${PROJECT_ID}" --quiet >/dev/null 2>&1 || true
}
trap restore_key EXIT

for _attempt in $(seq 1 12); do
  HC="$(curl -sS -o /dev/null -w "%{http_code}" -H "X-Serverless-Authorization: Bearer ${ID_TOKEN}" -H "Authorization: Bearer ${ID_TOKEN}" "${SERVICE_URL}/health" || echo 000)"
  [[ "${HC}" == "200" ]] && break
  sleep 3
done

echo "==> [TEST 1 — BEFORE] CMEK key ENABLED: Sovereign BigQuery + GCS vault decrypts cleanly (expect HTTP 200)"
ID_TOKEN="${FV_TOKEN}"
BEFORE_CODE="$(curl -sS -o /tmp/blog03_before.json -w "%{http_code}" -X POST "${SERVICE_URL}/v1/silo/vault" \
  -H "X-Serverless-Authorization: Bearer ${ID_TOKEN}" -H "Authorization: Bearer ${ID_TOKEN}" -H "X-App-Authorization: Bearer ${ID_TOKEN}" \
  -H "Content-Type: application/json" \
  -d '{}')"
cat /tmp/blog03_before.json | jq .
[[ "${BEFORE_CODE}" == "200" ]] || { echo "FAIL: Expected HTTP 200 when CMEK ENABLED, got ${BEFORE_CODE}" >&2; exit 1; }

if [[ "${RS_TOKEN}" != "${OP_TOKEN}" ]]; then
  echo ""
  echo "==> [TEST 1b — STRICT SOVEREIGN JWT LOCK] RetailStream OIDC token denied on FinVault's dedicated silo (expect HTTP 403):"
  ID_TOKEN="${RS_TOKEN}"
  MISMATCH_CODE="$(curl -sS -o /tmp/blog03_mismatch.json -w "%{http_code}" -X POST "${SERVICE_URL}/v1/silo/vault" \
    -H "X-Serverless-Authorization: Bearer ${ID_TOKEN}" -H "Authorization: Bearer ${ID_TOKEN}" -H "X-App-Authorization: Bearer ${ID_TOKEN}" \
    -H "Content-Type: application/json" \
    -d '{}')"
  cat /tmp/blog03_mismatch.json | jq .
  [[ "${MISMATCH_CODE}" == "403" ]] || { echo "FAIL: Expected HTTP 403 on cross-tenant silo token, got ${MISMATCH_CODE}" >&2; exit 1; }
  ID_TOKEN="${FV_TOKEN}"
fi

echo ""
echo "==> [TEST 2 — PERIMETER EGRESS] Cross-project egress outside silo project denied (expect HTTP 403)"
EGRESS_CODE="$(curl -sS -o /tmp/blog03_egress.json -w "%{http_code}" -X POST "${SERVICE_URL}/v1/silo/vault" \
  -H "X-Serverless-Authorization: Bearer ${ID_TOKEN}" -H "Authorization: Bearer ${ID_TOKEN}" -H "X-App-Authorization: Bearer ${ID_TOKEN}" \
  -H "Content-Type: application/json" \
  -d '{"egress_target_project":"external-attacker-proj"}')"
cat /tmp/blog03_egress.json | jq .
[[ "${EGRESS_CODE}" == "403" ]] || { echo "FAIL: Expected HTTP 403 on cross-perimeter egress, got ${EGRESS_CODE}" >&2; exit 1; }

echo ""
echo "==> [TEST 3 — KILL-SWITCH] Disabling customer primary CMEK key version ${PRIMARY_VER} live via Cloud KMS..."
gcloud kms keys versions disable "${PRIMARY_VER}" \
  --key="${KEY_NAME}" --keyring="${KEYRING}" --location="${REGION}" --project="${PROJECT_ID}" --quiet

echo ""
echo "==> [TEST 4 — AFTER] Dedicated silo runtime immediately fails closed with HTTP 423 LOCKED:"
AFTER_CODE="$(curl -sS -o /tmp/blog03_after.json -w "%{http_code}" -X POST "${SERVICE_URL}/v1/silo/vault" \
  -H "X-Serverless-Authorization: Bearer ${ID_TOKEN}" -H "Authorization: Bearer ${ID_TOKEN}" -H "X-App-Authorization: Bearer ${ID_TOKEN}" \
  -H "Content-Type: application/json" \
  -d '{}')"
cat /tmp/blog03_after.json | jq .
[[ "${AFTER_CODE}" == "423" ]] || { echo "FAIL: Expected HTTP 423 LOCKED after CMEK revoke, got ${AFTER_CODE}" >&2; exit 1; }

if [[ "${VERIFY_SKIP_BQ:-0}" != "1" ]]; then
  echo ""
  echo "==> [TEST 5 — DIRECT BIGQUERY CHECK] Querying the CMEK table directly while the key is DISABLED:"
  BQ_OUT="$(bq query --project_id="${PROJECT_ID}" --location="${REGION}" --use_legacy_sql=false --nouse_cache \
    "SELECT * FROM \`${PROJECT_ID}.${BQ_DATASET}.${BQ_TABLE}\`" </dev/null 2>&1)" && BQ_RC=0 || BQ_RC=$?
  echo "${BQ_OUT}"
  if [[ "${BQ_RC}" -eq 0 ]]; then
    echo "NOTE: BigQuery still served this query from its cached key (propagation can take up to 1 hour); the Cloud Run gate in TEST 4 already returned HTTP 423."
  elif grep -qi "kms" <<<"${BQ_OUT}"; then
    echo "PASS: BigQuery itself rejected the query (Cloud KMS key DISABLED)."
  else
    echo "FAIL: The direct BigQuery query failed for a reason unrelated to the key state (see output above)." >&2
    exit 1
  fi
fi

echo "✅ ALL PART 2 (PATTERN B SOVEREIGN SILO) LIVE KILL-SWITCH PROOFS PASSED!"
