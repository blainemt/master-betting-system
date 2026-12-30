#!/usr/bin/env bash
# CoS-108 fail-closed compute-plane router for Model Researcher (Dec 26 2026).
#
# CoS-108 (BLAINE_STANDING_ORDERS.md, Dec 26 8:20 PM PT): the 15 GiB shared box is the
# control plane only (live execution, recorder, :8787, browser, light orchestration) and
# must keep >= 3 GiB available RAM. ALL heavy Python training, feature rebuilds
# (rebuild_freezes), and model backtests/sweeps go to Runpod first.
# CoS-111 (Dec 29 2026, 11:23 PM PT): Runpod until exhausted, then Agent37 only.
# The shared runner (research/agent37_fleet/agent37_runner.py) selects the provider automatically.
#
# This helper is pure bash + awk (a few MB). It NEVER runs the research script locally.
# If the remote path is unavailable it refuses (exit 3); it never falls back to local.
#
# Usage:
#   bash research/model_researcher/cos108_offload.sh ram
#       Print MemAvailable; exit 0 if >= 3 GiB, exit 1 if below the CoS-108 floor.
#   bash research/model_researcher/cos108_offload.sh plan   --script S [--input F]... [-- args]
#   bash research/model_researcher/cos108_offload.sh plan   --manifest M [--input F]...
#       Validate the job with `agent37_runner.py run-batch --dry-run` (creates no sandboxes).
#   bash research/model_researcher/cos108_offload.sh submit --script S ... (same flags)
#       Run the job on Runpod, or on Agent37 only if Runpod is exhausted (spends prepaid balance).
#
# Runner flags accepted and passed through: --script --manifest --parallel --input --pip
#   --memory {4,8,16,32} --disk --type --timeout --max-cost --total-budget --output-dir
# Script args go after `--`.
set -u

REPO=${REPO:-/workspace/master-betting}
RUNNER="$REPO/research/agent37_fleet/agent37_runner.py"
FLOOR_KIB=${COS108_FLOOR_KIB:-3145728}   # 3 GiB

mem_avail_kib() { awk '/^MemAvailable:/ {print $2}' /proc/meminfo; }

ram_report() {
  local kib; kib=$(mem_avail_kib)
  printf 'CoS-108 RAM: MemAvailable=%d MiB floor=%d MiB -> %s\n' "$((kib / 1024))" "$((FLOOR_KIB / 1024))" \
    "$([ "$kib" -ge "$FLOOR_KIB" ] && echo OK || echo BELOW_FLOOR)"
  [ "$kib" -ge "$FLOOR_KIB" ]
}

refuse() { echo "CoS-108 REFUSED: $*" >&2; exit 3; }

cmd=${1:-}; shift || true
case "$cmd" in
  route)
    python3 -S "$REPO/research/runpod_gpu/runpod_budget.py" route || echo agent37
    ;;
  ram)
    ram_report; exit $?
    ;;
  plan|submit)
    [ -s "$RUNNER" ] || refuse "Agent37 runner missing at $RUNNER; do not run the job locally."
    [ -r /home/box/.agent37_api_key ] || refuse "Agent37 API key file not readable; do not run the job locally."
    has_job=0; pass=()
    while [ $# -gt 0 ]; do
      case "$1" in
        --script|--manifest) has_job=1; pass+=("$1");;
        --dry-run) cmd=plan ;;  # an explicit --dry-run can only downgrade to a dry run, never launch
        *) pass+=("$1");;
      esac
      shift
    done
    [ "$has_job" -eq 1 ] || refuse "need --script or --manifest."
    ram_report || echo "CoS-108 note: local RAM is below the 3 GiB floor; remote run still allowed, keep this controller tiny." >&2
    cd "$REPO" || refuse "repo missing"
    provider=$(python3 -S "$REPO/research/runpod_gpu/runpod_budget.py" route) || provider=agent37
    case "$provider" in
      runpod|agent37) ;;
      *) refuse "unknown compute provider; do not run the job locally." ;;
    esac
    echo "CoS-111 compute route: $provider (Runpod first, then Agent37 only)" >&2
    if [ "$cmd" = plan ]; then
      exec python3 "$RUNNER" run-batch --dry-run "${pass[@]}"
    else
      exec python3 "$RUNNER" run-batch "${pass[@]}"
    fi
    ;;
  *)
    sed -n '2,30p' "$0"
    exit 2
    ;;
esac
