#!/usr/bin/env bash
# Shared interactive pre-flight & input helper for Cymbal runnable blog starters.
# Prompts ONLY for missing values when attached to an interactive terminal (TTY)
# and NON_INTERACTIVE != 1. Non-interactive / CI runs stay strictly fail-closed.

cymbal_is_interactive() {
  [[ "${NON_INTERACTIVE:-0}" != "1" && -t 0 && -t 1 ]]
}

cymbal_trim() {
  local s="${1:-}"
  s="${s#"${s%%[![:space:]]*}"}"
  s="${s%"${s##*[![:space:]]}"}"
  printf '%s' "${s}"
}

cymbal_ensure_gcloud_account() {
  ACTIVE_ACCOUNT="$(gcloud config get-value account 2>/dev/null || true)"
  if [[ -z "${ACTIVE_ACCOUNT}" || "${ACTIVE_ACCOUNT}" == "(unset)" ]]; then
    if cymbal_is_interactive; then
      echo "==> No active gcloud account found."
      read -r -p "Press Enter to run 'gcloud auth login' now (or Ctrl-C to cancel)... " _ || exit 1
      gcloud auth login
      ACTIVE_ACCOUNT="$(gcloud config get-value account 2>/dev/null || true)"
    fi
  fi
  if [[ -z "${ACTIVE_ACCOUNT}" || "${ACTIVE_ACCOUNT}" == "(unset)" ]]; then
    echo "ERROR: No active gcloud account found. Run: gcloud auth login" >&2
    exit 1
  fi
}

cymbal_ensure_project_id() {
  PROJECT_ID="${PROJECT_ID:-$(gcloud config get-value project 2>/dev/null || true)}"
  if [[ "${PROJECT_ID}" == "(unset)" ]]; then
    PROJECT_ID=""
  fi
  if [[ -n "${PROJECT_ID}" ]]; then
    return 0
  fi

  if ! cymbal_is_interactive; then
    echo 'ERROR: No active GCP project found. Run: gcloud config set project "YOUR_PROJECT_ID"' >&2
    exit 1
  fi

  echo ""
  echo "==> No active Google Cloud project is set."
  local -a _projs=()
  local _line
  while IFS= read -r _line; do
    _line="$(cymbal_trim "${_line}")"
    [[ -n "${_line}" ]] && _projs+=("${_line}")
  done < <(gcloud projects list --format='value(projectId)' --sort-by=projectId --limit=15 2>/dev/null || true)

  if [[ ${#_projs[@]} -gt 0 ]]; then
    echo "    Accessible projects (showing up to 15):"
    local _i
    for _i in "${!_projs[@]}"; do
      printf '      %2d) %s\n' "$((_i + 1))" "${_projs[$_i]}"
    done
  fi

  local _attempt _choice
  for _attempt in 1 2 3 4 5; do
    if [[ ${#_projs[@]} -gt 0 ]]; then
      read -r -p "    Enter GCP Project ID (or number 1-${#_projs[@]}): " _choice || exit 1
    else
      read -r -p "    Enter GCP Project ID: " _choice || exit 1
    fi
    _choice="$(cymbal_trim "${_choice}")"
    if [[ "${_choice}" =~ ^[0-9]+$ && ${#_projs[@]} -gt 0 ]]; then
      if (( _choice >= 1 && _choice <= ${#_projs[@]} )); then
        _choice="${_projs[$((_choice - 1))]}"
      else
        echo "    Invalid selection '${_choice}'. Choose 1-${#_projs[@]} or type a project ID." >&2
        continue
      fi
    fi
    if [[ "${_choice}" =~ ^[a-z][a-z0-9.:-]{4,60}$ ]]; then
      PROJECT_ID="${_choice}"
      CYMBAL_PROMPTED=1
      if gcloud config set project "${PROJECT_ID}" --quiet >/dev/null 2>&1; then
        echo "    Saved active gcloud project: ${PROJECT_ID}"
      fi
      return 0
    fi
    echo "    Please enter a valid GCP project ID (e.g., my-sandbox-project-123)." >&2
  done

  echo 'ERROR: No valid GCP project ID provided. Run: gcloud config set project "YOUR_PROJECT_ID"' >&2
  exit 1
}

cymbal_check_billing() {
  local _attempt _state _next
  for _attempt in 1 2 3; do
    _state="$(gcloud billing projects describe "${PROJECT_ID}" --format='value(billingEnabled)' 2>/dev/null || true)"
    if [[ "${_state}" != "False" ]]; then
      return 0
    fi
    echo "ERROR: Billing is disabled on project '${PROJECT_ID}'." >&2
    if ! cymbal_is_interactive; then
      echo "Link a billing account before deploying: gcloud billing projects link \"${PROJECT_ID}\" --billing-account=BILLING_ACCOUNT_ID" >&2
      exit 1
    fi
    echo "    Link billing with: gcloud billing projects link \"${PROJECT_ID}\" --billing-account=BILLING_ACCOUNT_ID"
    echo "    (Console: https://console.cloud.google.com/billing/linkedaccount?project=${PROJECT_ID})"
    read -r -p "    Enter a different billing-enabled Project ID (or press Enter to exit): " _next || exit 1
    _next="$(cymbal_trim "${_next}")"
    if [[ -z "${_next}" ]]; then
      exit 1
    fi
    PROJECT_ID="${_next}"
    CYMBAL_PROMPTED=1
    gcloud config set project "${PROJECT_ID}" --quiet >/dev/null 2>&1 || true
  done
  echo "ERROR: Billing is still disabled on project '${PROJECT_ID}'." >&2
  exit 1
}

# Usage: cymbal_prompt_deploy_options <has_kms:0|1> <has_spoke:0|1> <has_modes:0|1>
# Call BEFORE applying default values to REGION / SPOKE_PROJECT_ID / mode env vars.
cymbal_prompt_deploy_options() {
  local has_kms="${1:-0}"
  local has_spoke="${2:-0}"
  local has_modes="${3:-0}"

  local had_region="${REGION+x}"
  local had_spoke="${SPOKE_PROJECT_ID+x}"
  local had_email="${ALERT_NOTIFICATION_EMAIL+x}"
  local had_mode=""
  if [[ -n "${STRICT_JWT_TENANT_BINDING+x}${KMS_PROTECTION_LEVEL+x}${ENABLE_LIVE_GEMINI+x}${ENABLE_MONITORING_ALERTS+x}${TF_VARS_FILE+x}" ]]; then
    had_mode="x"
  fi

  if cymbal_is_interactive; then
    local _in
    if [[ -z "${had_region}" ]]; then
      read -r -p "GCP region [us-central1]: " _in || exit 1
      _in="$(cymbal_trim "${_in}")"
      REGION="${_in:-us-central1}"
      CYMBAL_PROMPTED=1
    fi

    if [[ "${has_spoke}" == "1" && -z "${had_spoke}" ]]; then
      read -r -p "Optional separate Spoke project ID [Enter for single-project '${PROJECT_ID}']: " _in || exit 1
      SPOKE_PROJECT_ID="$(cymbal_trim "${_in}")"
      CYMBAL_PROMPTED=1
    fi

    if [[ "${has_modes}" == "1" && -z "${had_mode}" ]]; then
      echo ""
      echo "Choose deployment mode:"
      if [[ "${has_kms}" == "1" ]]; then
        echo "  1) Sandbox (default)  - SOFTWARE KMS, body tenant_id allowed, no live Gemini or 5xx alerts"
        echo "  2) Hardened / Eval    - strict JWT binding, Cloud HSM KMS, live Gemini, 5xx alert email"
      else
        echo "  1) Sandbox (default)  - body tenant_id allowed, no live Gemini or 5xx alerts"
        echo "  2) Hardened / Eval    - strict JWT binding, live Gemini, 5xx alert email"
      fi
      read -r -p "Select mode [1]: " _in || exit 1
      _in="$(cymbal_trim "${_in}")"
      case "${_in:-1}" in
        1)
          ;;
        2)
          STRICT_JWT_TENANT_BINDING=1
          ENABLE_LIVE_GEMINI=1
          ENABLE_MONITORING_ALERTS=1
          [[ "${has_kms}" == "1" ]] && KMS_PROTECTION_LEVEL="HSM"
          ;;
        *)
          echo "ERROR: Invalid mode '${_in}'. Enter 1 or 2." >&2
          exit 1
          ;;
      esac
      CYMBAL_PROMPTED=1
    fi

    if [[ "${ENABLE_MONITORING_ALERTS:-0}" == "1" || "${ENABLE_MONITORING_ALERTS:-0}" == "true" ]]; then
      if [[ -z "${had_email}" || -z "${ALERT_NOTIFICATION_EMAIL:-}" ]]; then
        local _def_email=""
        if [[ "${ACTIVE_ACCOUNT}" != *"gserviceaccount.com" ]]; then
          _def_email="${ACTIVE_ACCOUNT}"
        fi
        if [[ -n "${_def_email}" ]]; then
          read -r -p "5xx alert notification email [${_def_email}]: " _in || exit 1
          _in="$(cymbal_trim "${_in}")"
          ALERT_NOTIFICATION_EMAIL="${_in:-${_def_email}}"
        else
          read -r -p "5xx alert notification email (required for E1 --require-prod-posture; Enter to skip): " _in || exit 1
          ALERT_NOTIFICATION_EMAIL="$(cymbal_trim "${_in}")"
        fi
        CYMBAL_PROMPTED=1
      fi
    fi
  fi

  REGION="${REGION:-us-central1}"
  AR_REPO="${AR_REPO:-cymbal-ge-examples}"
  [[ "${has_spoke}" == "1" ]] && SPOKE_PROJECT_ID="${SPOKE_PROJECT_ID:-}"
  if [[ "${has_modes}" == "1" ]]; then
    ENABLE_LIVE_GEMINI="${ENABLE_LIVE_GEMINI:-0}"
    ENABLE_MONITORING_ALERTS="${ENABLE_MONITORING_ALERTS:-0}"
    ALERT_NOTIFICATION_EMAIL="${ALERT_NOTIFICATION_EMAIL:-}"
    STRICT_JWT_TENANT_BINDING="${STRICT_JWT_TENANT_BINDING:-0}"
    [[ "${has_kms}" == "1" ]] && KMS_PROTECTION_LEVEL="${KMS_PROTECTION_LEVEL:-SOFTWARE}"
    TF_STATE_BUCKET="${TF_STATE_BUCKET:-}"
    TF_VARS_FILE="${TF_VARS_FILE:-}"
  fi
}

cymbal_confirm_deploy() {
  if cymbal_is_interactive && [[ "${CYMBAL_PROMPTED:-0}" == "1" && "${AUTO_APPROVE:-0}" != "1" ]]; then
    local _ans
    read -r -p "Proceed with deployment to '${PROJECT_ID}' (${REGION})? [Y/n]: " _ans || exit 1
    _ans="$(cymbal_trim "${_ans}")"
    if [[ "${_ans}" =~ ^[Nn] ]]; then
      echo "Cancelled."
      exit 0
    fi
  fi
}

cymbal_confirm_destroy() {
  if cymbal_is_interactive && [[ "${AUTO_APPROVE:-0}" != "1" ]]; then
    local _ans
    read -r -p "Destroy Terraform resources in project '${PROJECT_ID}' (${REGION})? [y/N]: " _ans || exit 1
    _ans="$(cymbal_trim "${_ans}")"
    if [[ ! "${_ans}" =~ ^[Yy] ]]; then
      echo "Cancelled."
      exit 0
    fi
  fi
}

cymbal_resolve_tfvars_file() {
  local script_dir="${1}"
  if [[ -z "${TF_VARS_FILE:-}" ]]; then
    return 0
  fi
  if [[ "${TF_VARS_FILE}" == /* ]]; then
    if [[ ! -f "${TF_VARS_FILE}" ]]; then
      echo "ERROR: TF_VARS_FILE not found: ${TF_VARS_FILE}" >&2
      exit 1
    fi
    return 0
  fi
  local _cand
  for _cand in "${PWD}/${TF_VARS_FILE}" "${script_dir}/${TF_VARS_FILE}" "${script_dir}/terraform/${TF_VARS_FILE}"; do
    if [[ -f "${_cand}" ]]; then
      TF_VARS_FILE="$(cd "$(dirname "${_cand}")" && pwd)/$(basename "${_cand}")"
      return 0
    fi
  done
  echo "ERROR: TF_VARS_FILE not found: ${TF_VARS_FILE}" >&2
  exit 1
}
