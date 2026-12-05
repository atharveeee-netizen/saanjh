#!/usr/bin/env bash
# SAANJH remediation verification.
#
# Usage:
#   remediation/verify.sh <repo-dir>                         # verify a checkout as-is
#   remediation/verify.sh --apply <patch-dir> <work-dir>     # fresh clone of upstream at f633251,
#                                                            # `git am` the patch series, then verify
# Env:
#   PY=python3      interpreter with requirements.txt installed (+ platformio for firmware)
#   SKIP_FW=1       skip firmware steps
#   SKIP_UI=1       skip UI steps
#   E2E_RUNS=3      number of consecutive e2e passes required (retries=0)
#
# Writes <repo>/remediation/verify_report.txt and exits non-zero on any failure.
set -u
UPSTREAM=${UPSTREAM:-https://github.com/atharveeee-netizen/saanjh}
BASE=${BASE:-f633251}
PY=${PY:-python3}
E2E_RUNS=${E2E_RUNS:-3}

if [ "${1:-}" = "--apply" ]; then
  PATCHES=$(cd "$2" && pwd); WORK=$3
  rm -rf "$WORK" && git clone -q "$UPSTREAM" "$WORK" && cd "$WORK" || exit 2
  git checkout -q "$BASE" && git checkout -q -b remediation-applied || exit 2
  git -c user.name=verify -c user.email=verify@localhost am -q --3way --keep-cr "$PATCHES"/*.patch \
    || { echo "PATCH APPLY FAILED"; git am --show-current-patch=diff | head -40; exit 3; }
  REPO=$(pwd)
else
  REPO=$(cd "${1:-.}" && pwd)
fi
cd "$REPO" || exit 2
LOG="$REPO/remediation/verify_logs"; mkdir -p "$LOG"
REPORT="$REPO/remediation/verify_report.txt"; : > "$REPORT"
FAIL=0
step() {  # step <name> <cmd...>
  local name=$1; shift
  local t0=$(date +%s)
  if ( "$@" ) >"$LOG/$name.log" 2>&1; then r=PASS; else r=FAIL; FAIL=1; fi
  printf '%-28s %s  (%ss)\n' "$name" "$r" "$(( $(date +%s) - t0 ))" | tee -a "$REPORT"
}

echo "SAANJH verification @ $(git rev-parse --short HEAD) on $(date -u +%FT%TZ)" | tee -a "$REPORT"

# --- Python: mirrors .github/workflows/ci.yml job "python" + "quickstart"
step contracts            $PY -m simulation.contracts
step pytest_all           $PY -m pytest -q -p no:cacheprovider
step remediation_tests    $PY -m pytest -q -p no:cacheprovider tests/test_remediation.py
step docs_sync            $PY scripts/render_results.py --check
step openapi              $PY scripts/export_openapi.py --check
step replay_revalidate    sh -c "$PY -m gateway.service --mode replay --nodes 3 --hours 6 --duration-min 45 --packet-loss 0.02 && $PY -m simulation.contracts"
step run_all_quick        $PY scripts/run_all.py --quick
step replay_deterministic sh -c "git diff --quiet -- gateway/data || { git diff --stat -- gateway/data; exit 1; }"
git checkout -q -- gateway/data 2>/dev/null

# --- UI: mirrors job "ui"
if [ "${SKIP_UI:-0}" != 1 ]; then
  step ui_data_sync       sh -c "$PY scripts/sync_ui_data.py && $PY scripts/sync_ui_data.py --check"
  step ui_npm_ci          sh -c "cd ui && npm ci --no-audit --no-fund"
  step ui_typecheck_build sh -c "cd ui && npm run typecheck && npm run build"
  step ui_audit_prod      sh -c "cd ui && npm audit --omit=dev --audit-level=high"
  for i in $(seq 1 "$E2E_RUNS"); do
    step "ui_e2e_run$i"   sh -c "cd ui && npm run test:e2e -- --workers=1 --retries=0 --trace off"
  done
fi

# --- Firmware: mirrors job "firmware"
if [ "${SKIP_FW:-0}" != 1 ]; then
  step fw_native_tests    sh -c "cd firmware/rak4631_node && pio test -e native"
  step fw_build_nodes     sh -c "cd firmware/rak4631_node && pio run -e node101 -e node102 -e node103"
fi

# --- Container: job "container" (needs docker; reported, not required here)
if command -v docker >/dev/null 2>&1 && docker info >/dev/null 2>&1; then
  step compose_config     docker compose config -q
  step docker_build       docker build -t saanjh:verify .
else
  echo "docker                       SKIP (no daemon)" | tee -a "$REPORT"
fi

# --- Remediation test summary by issue ID
$PY -m pytest -q -p no:cacheprovider tests/test_remediation.py -rA 2>/dev/null \
  | grep -E '^(PASSED|FAILED|ERROR)' | sed -E 's/ - .*//' >> "$REPORT"
echo "Overall: $([ $FAIL = 0 ] && echo PASS || echo FAIL)" | tee -a "$REPORT"
git status --short -- . ':!remediation/verify_logs' ':!remediation/verify_report.txt' | head -20 >> "$REPORT"
exit $FAIL
