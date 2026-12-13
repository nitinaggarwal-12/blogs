#!/usr/bin/env bash
# Live BEFORE -> ATOMIC CUTOVER -> AFTER verification for Part 3 (Pattern C Dynamic Hybrid + Private PSC + KMS ES256)
set -euo pipefail
export PATH="${HOME}/.local/bin:${PATH}"

if [[ "${VERIFY_USE_ENV:-0}" != "1" ]]; then
  unset HUB_URL PSC_ATTACHMENT PSC_IP
fi

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
HUB_URL="${HUB_URL:-$(terraform -chdir="${SCRIPT_DIR}/terraform" output -raw hub_router_url)}"
PSC_ATTACHMENT="${PSC_ATTACHMENT:-$(terraform -chdir="${SCRIPT_DIR}/terraform" output -raw psc_service_attachment)}"
PSC_IP="${PSC_IP:-$(terraform -chdir="${SCRIPT_DIR}/terraform" output -raw hub_psc_consumer_ip)}"
ID_TOKEN="${ID_TOKEN:-$(gcloud auth print-identity-token)}"
OP_TOKEN="${ID_TOKEN}"
TENANT_SAS_JSON="$(terraform -chdir="${SCRIPT_DIR}/terraform" output -json tenant_caller_service_accounts 2>/dev/null || echo '{}')"
mint_tenant_token() {
  local t="$1"
  local sa
  sa="$(echo "${TENANT_SAS_JSON}" | jq -r --arg t "${t}" '.[$t] // empty')"
  if [[ -n "${sa}" ]]; then
    gcloud auth print-identity-token --impersonate-service-account="${sa}" --audiences="${HUB_URL}" --include-email
  else
    echo "${OP_TOKEN}"
  fi
}
RS_TOKEN="$(mint_tenant_token retailstream)"

echo "==> Hub Router URL     : ${HUB_URL}"
echo "==> PSC Attachment     : ${PSC_ATTACHMENT}"
echo "==> Hub PSC Endpoint IP: ${PSC_IP}"

for _attempt in $(seq 1 12); do
  HC="$(curl -sS -o /dev/null -w "%{http_code}" -H "X-Serverless-Authorization: Bearer ${ID_TOKEN}" -H "Authorization: Bearer ${ID_TOKEN}" "${HUB_URL}/health" || echo 000)"
  [[ "${HC}" == "200" ]] && break
  sleep 3
done

echo ""
echo "==> [PRE-FLIGHT] Ensuring 'retailstream' starts cleanly on shared_pool (idempotent re-runs):"
curl -sS -X POST "${HUB_URL}/v1/admin/reset" \
  -H "X-Serverless-Authorization: Bearer ${ID_TOKEN}" -H "Authorization: Bearer ${ID_TOKEN}" -H "X-App-Authorization: Bearer ${ID_TOKEN}" \
  -H "Content-Type: application/json" \
  -d '{"tenant_id":"retailstream"}' | jq '{status,tenant_id,route_version}'

echo ""
echo "==> [TEST 1 — BEFORE] Standard tenant 'retailstream' hits single Hub URL -> routed to shared_pool (Cloud KMS ES256 ctx+jwt):"
ID_TOKEN="${RS_TOKEN}"
BEFORE_JSON="$(curl -sS -X POST "${HUB_URL}/v1/hybrid/turn" \
  -H "X-Serverless-Authorization: Bearer ${ID_TOKEN}" -H "Authorization: Bearer ${ID_TOKEN}" -H "X-App-Authorization: Bearer ${ID_TOKEN}" \
  -H "Content-Type: application/json" \
  -d '{"tenant_id":"retailstream","prompt":"Analyze checkout conversion drop"}')"
echo "${BEFORE_JSON}" | jq .
echo "${BEFORE_JSON}" | jq -e '.backend_response.executed_by_role == "shared_pool" and .backend_response.ctx_verified_alg == "ES256_CLOUD_KMS"' >/dev/null

echo ""
echo "==> [TEST 2 — LIVE ATOMIC PROMOTION] Promoting 'retailstream' (Standard Pool -> Enterprise PSC Spoke) in Firestore:"
ID_TOKEN="${OP_TOKEN}"
curl -sS -X POST "${HUB_URL}/v1/admin/promote" \
  -H "X-Serverless-Authorization: Bearer ${ID_TOKEN}" -H "Authorization: Bearer ${ID_TOKEN}" -H "X-App-Authorization: Bearer ${ID_TOKEN}" \
  -H "Content-Type: application/json" \
  -d '{"tenant_id":"retailstream"}' | jq .

echo ""
echo "==> [TEST 3 — AFTER] Exact same Hub URL immediately routes 'retailstream' over private PSC tunnel to enterprise_spoke (0 dropped turns):"
ID_TOKEN="${RS_TOKEN}"
AFTER_JSON="$(curl -sS -X POST "${HUB_URL}/v1/hybrid/turn" \
  -H "X-Serverless-Authorization: Bearer ${ID_TOKEN}" -H "Authorization: Bearer ${ID_TOKEN}" -H "X-App-Authorization: Bearer ${ID_TOKEN}" \
  -H "Content-Type: application/json" \
  -d '{"tenant_id":"retailstream","prompt":"Analyze checkout conversion drop post-cutover"}')"
echo "${AFTER_JSON}" | jq .
echo "${AFTER_JSON}" | jq -e '.backend_response.executed_by_role == "enterprise_spoke" and .hub_route.topology == "PATTERN_C_HYBRID_PSC_SPOKE" and .hub_route.data_plane_transport == "PRIVATE_SERVICE_CONNECT_L7_ILB"' >/dev/null

echo "✅ ALL PART 3 (PATTERN C HYBRID PSC CUTOVER + KMS ES256) LIVE PROOFS PASSED!"
