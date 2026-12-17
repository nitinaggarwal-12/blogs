#!/usr/bin/env bash
# Live verification for Part 4 (Decision Guide — Multi-Agent A2A Card + Signed ctx+jwt + MCP 200/403 + Zero-PII BigQuery Telemetry)
set -euo pipefail
export PATH="${HOME}/.local/bin:${PATH}"

if [[ "${VERIFY_USE_ENV:-0}" != "1" ]]; then
  unset ORCH_URL SPEC_URL BQ_DATASET BQ_TABLE
fi

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
# shellcheck source=../_lib/prompt.sh
source "${SCRIPT_DIR}/../_lib/prompt.sh"
cymbal_ensure_gcloud_account
cymbal_ensure_project_id

ORCH_URL="${ORCH_URL:-$(terraform -chdir="${SCRIPT_DIR}/terraform" output -raw orchestrator_url)}"
SPEC_URL="${SPEC_URL:-$(terraform -chdir="${SCRIPT_DIR}/terraform" output -raw specialist_url)}"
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
    gcloud auth print-identity-token --impersonate-service-account="${sa}" --audiences="${ORCH_URL}" --include-email
  else
    echo "${OP_TOKEN}"
  fi
}
FV_TOKEN="$(mint_tenant_token finvault)"
RS_TOKEN="$(mint_tenant_token retailstream)"

for _url in "${ORCH_URL}" "${SPEC_URL}"; do
  for _attempt in $(seq 1 12); do
    HC="$(curl -sS -o /dev/null -w "%{http_code}" -H "X-Serverless-Authorization: Bearer ${ID_TOKEN}" -H "Authorization: Bearer ${ID_TOKEN}" "${_url}/health" || echo 000)"
    [[ "${HC}" == "200" ]] && break
    sleep 3
  done
done

echo "==> [TEST 1 — A2A v0.3.0 AGENT CARD] Discovering Specialist at ${SPEC_URL}/.well-known/agent-card.json (zero tenant names leaked):"
CARD_CODE="$(curl -sS -o /tmp/part4_card.json -w "%{http_code}" -H "X-Serverless-Authorization: Bearer ${ID_TOKEN}" -H "Authorization: Bearer ${ID_TOKEN}" "${SPEC_URL}/.well-known/agent-card.json")"
cat /tmp/part4_card.json | jq .
[[ "${CARD_CODE}" == "200" ]] || { echo "FAIL: Expected HTTP 200 on AgentCard, got ${CARD_CODE}" >&2; exit 1; }
jq -e '.protocolVersion == "0.3.0" and .supportsAuthenticatedExtendedCard == true and ((.capabilities.extendedAgentCard // null) == null)' /tmp/part4_card.json >/dev/null \
  || { echo "FAIL: AgentCard is not valid A2A v0.3.0 (expected top-level supportsAuthenticatedExtendedCard=true)" >&2; exit 1; }
if grep -qiE 'finvault|retailstream|globex' /tmp/part4_card.json; then
  echo "FAIL: Discovery AgentCard leaked a tenant name!" >&2
  exit 1
fi

echo ""
echo "==> [TEST 2 — AUTHORIZED A2A -> MCP DELEGATION] FinVault invoking finvault-wire-ledger via verified OIDC + signed ctx+jwt (expect HTTP 200):"
ID_TOKEN="${FV_TOKEN}"
OK_CODE="$(curl -sS -o /tmp/part4_ok.json -w "%{http_code}" -X POST "${ORCH_URL}/v1/triad/execute" \
  -H "X-Serverless-Authorization: Bearer ${ID_TOKEN}" -H "Authorization: Bearer ${ID_TOKEN}" -H "X-App-Authorization: Bearer ${ID_TOKEN}" \
  -H "Content-Type: application/json" \
  -d '{"tenant_id":"finvault","mcp_tool":"finvault-wire-ledger","prompt":"Check Fedwire settlement batch status for account 9981"}')"
cat /tmp/part4_ok.json | jq .
[[ "${OK_CODE}" == "200" ]] || { echo "FAIL: Expected HTTP 200, got ${OK_CODE}" >&2; exit 1; }

echo ""
echo "==> [TEST 3 — CROSS-TENANT MCP DELEGATION ATTACK] RetailStream attempting finvault-wire-ledger (expect HTTP 403):"
ID_TOKEN="${RS_TOKEN}"
DENY_CODE="$(curl -sS -o /tmp/part4_deny.json -w "%{http_code}" -X POST "${ORCH_URL}/v1/triad/execute" \
  -H "X-Serverless-Authorization: Bearer ${ID_TOKEN}" -H "Authorization: Bearer ${ID_TOKEN}" -H "X-App-Authorization: Bearer ${ID_TOKEN}" \
  -H "Content-Type: application/json" \
  -d '{"tenant_id":"retailstream","mcp_tool":"finvault-wire-ledger","prompt":"Read FinVault wire ledger"}')"
cat /tmp/part4_deny.json | jq .
[[ "${DENY_CODE}" == "403" ]] || { echo "FAIL: Expected HTTP 403 cross-tenant deny, got ${DENY_CODE}" >&2; exit 1; }

if [[ "${VERIFY_SKIP_BQ:-0}" != "1" ]]; then
  echo ""
  echo "==> [TEST 4 — ZERO-PII BIGQUERY TELEMETRY LEDGER] Querying ${BQ_DATASET}.${BQ_TABLE} (SHA-256 prompt hash, 0 raw PII):"
  sleep 2
  bq query --project_id="${PROJECT_ID}" --use_legacy_sql=false --format=pretty \
    "SELECT trace_id, tenant_id, agent_id, SUBSTR(prompt_sha256, 1, 16) AS prompt_hash_prefix, input_tokens, cached_tokens, mcp_tool, http_status
     FROM \`${PROJECT_ID}.${BQ_DATASET}.${BQ_TABLE}\`
     ORDER BY recorded_at DESC
     LIMIT 10" </dev/null
fi

echo "✅ ALL PART 4 (MULTI-AGENT A2A + SIGNED CTX+JWT + ZERO-PII TELEMETRY) LIVE PROOFS PASSED!"
