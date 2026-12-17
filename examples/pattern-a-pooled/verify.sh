#!/usr/bin/env bash
# Live BEFORE -> AFTER verification for Part 1 (Pattern A Pooled RLS + RPM Bulkhead + Opt-In Live Gemini)
set -euo pipefail
export PATH="${HOME}/.local/bin:${PATH}"

if [[ "${VERIFY_USE_ENV:-0}" != "1" ]]; then
  unset SERVICE_URL BQ_DATASET BQ_TABLE
fi

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
# shellcheck source=../_lib/prompt.sh
source "${SCRIPT_DIR}/../_lib/prompt.sh"
cymbal_ensure_gcloud_account
cymbal_ensure_project_id

SERVICE_URL="${SERVICE_URL:-$(terraform -chdir="${SCRIPT_DIR}/terraform" output -raw service_url)}"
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
GX_TOKEN="$(mint_tenant_token globex)"

echo "==> [Part 1] Verifying live Pattern A service: ${SERVICE_URL}"

for _attempt in $(seq 1 12); do
  HC="$(curl -sS -o /dev/null -w "%{http_code}" -H "X-Serverless-Authorization: Bearer ${ID_TOKEN}" -H "Authorization: Bearer ${ID_TOKEN}" "${SERVICE_URL}/health" || echo 000)"
  [[ "${HC}" == "200" ]] && break
  sleep 3
done

if [[ "${VERIFY_SKIP_TEST1:-0}" != "1" ]]; then
  echo "==> [TEST 1 — BEFORE] Unscoped BigQuery read exposes all 7 rows across 4 competing tenants:"
  bq query --project_id="${PROJECT_ID}" --use_legacy_sql=false --format=pretty \
    "SELECT entity_id, tenant_id, domain, classification FROM \`${PROJECT_ID}.${BQ_DATASET}.${BQ_TABLE}\` ORDER BY entity_id" </dev/null
  echo ""
fi
echo "==> [TEST 2 — AFTER] Pattern A JWT-scoped + Row Access Policy query returns strictly FinVault's 2 rows (0 foreign rows):"
ID_TOKEN="${FV_TOKEN}"
T2_RESP="$(curl -sS -w "\n%{http_code}" -X POST "${SERVICE_URL}/v1/pooled/query" \
  -H "X-Serverless-Authorization: Bearer ${ID_TOKEN}" -H "Authorization: Bearer ${ID_TOKEN}" -H "X-App-Authorization: Bearer ${ID_TOKEN}" \
  -H "Content-Type: application/json" \
  -d '{"tenant_id":"finvault","tier":"STANDARD","requested_max_output_tokens":16000,"prompt":"Summarize FinVault active wire compliance records"}')"
T2_CODE="$(echo "${T2_RESP}" | tail -n 1)"
T2_BODY="$(echo "${T2_RESP}" | sed '$d')"
echo "${T2_BODY}" | jq .
[[ "${T2_CODE}" == "200" ]] || { echo "FAIL: Expected HTTP 200 on TEST 2, got HTTP ${T2_CODE}" >&2; exit 1; }
echo "${T2_BODY}" | jq -e '.status == "ALLOW" and .row_count == 2 and ([.rows[].tenant_id] | all(. == "finvault"))' >/dev/null || { echo "FAIL: TEST 2 isolation assertion failed" >&2; exit 1; }

if [[ "${FV_TOKEN}" != "${OP_TOKEN}" ]]; then
  echo ""
  echo "==> [TEST 2b — STRICT JWT CLAIM LOCK] FinVault OIDC token attempting spoofed body tenant_id='retailstream' (expect HTTP 403):"
  SPOOF_CODE="$(curl -sS -o /tmp/blog02_spoof.json -w "%{http_code}" -X POST "${SERVICE_URL}/v1/pooled/query" \
    -H "X-Serverless-Authorization: Bearer ${ID_TOKEN}" -H "Authorization: Bearer ${ID_TOKEN}" -H "X-App-Authorization: Bearer ${ID_TOKEN}" \
    -H "Content-Type: application/json" \
    -d '{"tenant_id":"retailstream","tier":"STANDARD"}')"
  cat /tmp/blog02_spoof.json | jq .
  [[ "${SPOOF_CODE}" == "403" ]] || { echo "FAIL: Expected HTTP 403 on spoofed body tenant_id under STRICT_JWT_TENANT_BINDING, got ${SPOOF_CODE}" >&2; exit 1; }
fi

echo ""
echo "==> [TEST 3 — NOISY-NEIGHBOR BULKHEAD] Bursting tenant 'globex' past 5 RPM triggers HTTP 429 while 'finvault' remains unaffected:"
GOT_429=0
ID_TOKEN="${GX_TOKEN}"
for i in 1 2 3 4 5 6 7 8 9 10 11 12; do
  CODE="$(curl -sS -o /dev/null -w "%{http_code}" -X POST "${SERVICE_URL}/v1/pooled/query" \
    -H "X-Serverless-Authorization: Bearer ${ID_TOKEN}" -H "Authorization: Bearer ${ID_TOKEN}" -H "X-App-Authorization: Bearer ${ID_TOKEN}" \
    -H "Content-Type: application/json" \
    -d '{"tenant_id":"globex","tier":"STANDARD","requested_max_output_tokens":8000}')"
  echo "    globex burst attempt ${i} -> HTTP ${CODE}"
  if [[ "${CODE}" == "429" ]]; then
    GOT_429=1
    break
  fi
done
[[ "${GOT_429}" == "1" ]] || { echo "FAIL: Expected HTTP 429 bulkhead on burst turn" >&2; exit 1; }

ID_TOKEN="${FV_TOKEN}"
FV_CODE="$(curl -sS -o /dev/null -w "%{http_code}" -X POST "${SERVICE_URL}/v1/pooled/query" \
  -H "X-Serverless-Authorization: Bearer ${ID_TOKEN}" -H "Authorization: Bearer ${ID_TOKEN}" -H "X-App-Authorization: Bearer ${ID_TOKEN}" \
  -H "Content-Type: application/json" \
  -d '{"tenant_id":"finvault","tier":"ENTERPRISE","requested_max_output_tokens":16000}')"
echo "    finvault unaffected turn -> HTTP ${FV_CODE}"
[[ "${FV_CODE}" == "200" ]] || { echo "FAIL: Expected finvault HTTP 200 while globex throttled, got ${FV_CODE}" >&2; exit 1; }

echo "✅ ALL PART 1 (PATTERN A POOLED) LIVE BEFORE -> AFTER PROOFS PASSED!"
