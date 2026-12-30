#!/usr/bin/env bash
# 24/7 single-stream Codex supervisor for model research (Blaine, Nov 28 2026).
# Modeled on research/overnight_nov3.sh and research/codex_buckwild_2026-11-17/forever2.sh.
# Starts the next round as soon as the previous ends. One live round at a time.
# Never touches live daemons or live DBs. Paper only. Local commits only.
#
# Dec 3 6:30 PM PT (Grok Bot coaching review, 7th coaching miss, rounds 454-469
# scored 0 newly scored comparisons): before each Codex launch, hash scoreable
# settled-grade and capture inputs. If the hash matches the one stored after the
# last 0-score round, log "NO_NEW_DATA skip" and sleep 3h instead of launching.
# Round 450's CBB capture stays sealed until about 2026-12-14; this supervisor
# and its prompt must not score or unseal it. An earlier "score after Dec 3
# finals" request is retracted.
set -u

# Paths are overridable so research/codex_manager/nodata_guard/test_guard.sh
# can source the helpers in a temp directory.
REPO=${REPO:-/workspace/master-betting}
D=${D:-$REPO/research/model_continuous}
NO_NEW_DATA_STATE=${NO_NEW_DATA_STATE:-$D/no_new_data_state}
NO_NEW_DATA_SLEEP=${NO_NEW_DATA_SLEEP:-1800}

# Inputs a round can actually score from (also listed in
# research/model_continuous/NO_NEW_DATA_GUARD.md):
#   - CURRENT 6 settled grades: lanes/nba_gamelines/round_6/grades.jsonl
#   - data/real_kalshi_combos.jsonl (ticket + settlement log)
#   - research/mass_search/data/k_legs.parquet, g_lines.parquet, inputs_fingerprint.txt
#   - research/forward_tracker/results.jsonl (settled tracker results)
#   - research/strategy_lab real_legs_graded.json, chalk_capture settled.jsonl,
#     exp131 graded.jsonl
#   - freeze_* capture artifacts under research/model_continuous/ (ls of those
#     dirs only; one level; no recursive find/rg over data/ or *.db*)
# Intentionally excluded, because a change would launch a round that still
# cannot score, or would unseal a closed look:
#   - forecasts.jsonl (can change without new settled grades; r468)
#   - quote_time_log/log snaps and forward_tracker/log.jsonl (live captures
#     update throughout the day; they are not scoreable until settlements land)
#   - round_450/data, research/ncaab/capture, research/cbb_track_*/shadow, data/cbb
#     (round 450 stays sealed until about 2026-12-14)
# Regular files: size + sha256 (content-addressed). Dirs and DBs: size+mtime
# only; DB contents are never hashed. Full sha256 of the file set is ~40ms.
score_input_files() {
  printf '%s\n' \
    "$REPO/research/codex_buckwild_2026-11-17/lanes/nba_gamelines/round_6/grades.jsonl" \
    "$REPO/data/real_kalshi_combos.jsonl" \
    "$REPO/research/mass_search/data/k_legs.parquet" \
    "$REPO/research/mass_search/data/g_lines.parquet" \
    "$REPO/research/mass_search/data/inputs_fingerprint.txt" \
    "$REPO/research/forward_tracker/results.jsonl" \
    "$REPO/research/strategy_lab/real_legs_graded.json" \
    "$REPO/research/strategy_lab/chalk_capture/data/settled.jsonl" \
    "$REPO/research/strategy_lab/exp131_nhl_points_yes_forward_data/graded.jsonl" \
    "$REPO/data/real_bets" \
    "$REPO/data/game_lines.db"
}

score_input_dirs() {
  if [ -d "$D" ]; then
    ls -1d "$D"/freeze_* 2>/dev/null || true
  fi
}

_is_db_path() {
  case "$1" in
    *.db|*.db.*|*.sqlite|*.sqlite3|*.box-store-snap-*) return 0 ;;
    *) return 1 ;;
  esac
}

# One manifest line. Regular files: path, size, sha256, file (content-
# addressed; a rewrite of identical bytes does not look new). Dirs and
# DBs: path, size, mtime, kind (stat-only; DB contents never hashed).
_manifest_one() {
  local p=$1 sha
  if [ ! -e "$p" ]; then
    printf 'MISSING\t%s\n' "$p"
    return
  fi
  if [ -d "$p" ]; then
    printf '%s\t%s\t%s\t%s\n' "$p" "$(stat -c '%s' "$p")" "$(stat -c '%Y' "$p")" "dir"
  elif _is_db_path "$p"; then
    printf '%s\t%s\t%s\t%s\n' "$p" "$(stat -c '%s' "$p")" "$(stat -c '%Y' "$p")" "db-stat"
  else
    sha=$(sha256sum -- "$p" | awk '{print $1}')
    printf '%s\t%s\t%s\t%s\n' "$p" "$(stat -c '%s' "$p")" "$sha" "file"
  fi
}

emit_score_input_manifest() {
  local f dir ent
  while IFS= read -r f; do
    [ -n "$f" ] || continue
    _manifest_one "$f"
  done < <(score_input_files)
  while IFS= read -r dir; do
    [ -n "$dir" ] || continue
    _manifest_one "$dir"
    if [ -d "$dir" ]; then
      # ls only, one level; no find/rg over data/ or *.db*
      ls -1A "$dir" 2>/dev/null | while IFS= read -r ent; do
        [ -n "$ent" ] || continue
        _manifest_one "$dir/$ent"
      done
    fi
  done < <(score_input_dirs)
}

hash_score_inputs() {
  emit_score_input_manifest | LC_ALL=C sort | sha256sum | awk '{print $1}'
}

read_stored_zero_hash() {
  [ -s "$NO_NEW_DATA_STATE" ] || { echo ""; return; }
  awk -F= '/^HASH=/{print $2; exit}' "$NO_NEW_DATA_STATE"
}

record_zero_score_hash() {
  local n=${1:-} h
  h=$(hash_score_inputs)
  mkdir -p "$(dirname "$NO_NEW_DATA_STATE")"
  cat > "$NO_NEW_DATA_STATE" <<EOF
HASH=$h
ROUND=$n
WHEN=$(date '+%F %T %Z')
EOF
}

clear_zero_score_hash() {
  # Overwrite rather than delete: keep a trace that a >0 round cleared the skip.
  if [ -e "$NO_NEW_DATA_STATE" ] || [ -n "${1:-}" ]; then
    mkdir -p "$(dirname "$NO_NEW_DATA_STATE")"
    cat > "$NO_NEW_DATA_STATE" <<EOF
HASH=
ROUND=${1:-}
WHEN=$(date '+%F %T %Z')
REASON=scored_positive
EOF
  fi
}

# Return 0 if we should skip the launch (hash equals last 0-score hash).
no_new_data_should_skip() {
  local stored current
  stored=$(read_stored_zero_hash)
  [ -n "$stored" ] || return 1
  current=$(hash_score_inputs)
  [ "$current" = "$stored" ]
}

# Engine selection (Dec 16 2026): Freebuff by default because Codex is out of usage
# until Jan 9 2027. Fallback: MODEL_CONTINUOUS_ENGINE=codex, or write "codex" into
# research/model_continuous/ENGINE. Freebuff slot rules: freebuff_engine.sh.
# Dec 17 2026: "opencode" is also accepted (MODEL_CONTINUOUS_ENGINE=opencode or ENGINE
# file), and a freebuff round that waits for a slot longer than MC_FB_MAX_WAIT_SEC
# falls back to OpenCode for that round only (see mc_fb_wait_or_fallback).
ENGINE=${MODEL_CONTINUOUS_ENGINE:-}
if [ -z "$ENGINE" ] && [ -s "$D/ENGINE" ]; then
  ENGINE=$(tr -dc 'a-z' < "$D/ENGINE")
fi
ENGINE=${ENGINE:-freebuff}
case "$ENGINE" in
  freebuff|codex|opencode) ;;
  *) ENGINE=freebuff ;;
esac
# shellcheck source=/dev/null
. "$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)/freebuff_engine.sh"

# Freebuff slot-wait cap and OpenCode fallback (Dec 17 2026, coach escalation:
# round 499 waited at FREEBUFF_SLOT from 05:07 to 15:08 PT because this wait had no
# timeout). After MC_FB_MAX_WAIT_SEC of waiting, the round runs on OpenCode instead.
MC_FB_MAX_WAIT_SEC=${MC_FB_MAX_WAIT_SEC:-1800}
case "$MC_FB_MAX_WAIT_SEC" in
  ''|*[!0-9]*) MC_FB_MAX_WAIT_SEC=1800 ;;
esac
MC_OPENCODE_BIN=${MC_OPENCODE_BIN:-$HOME/.opencode/bin/opencode}
# $0-cost free model: works without OPENCODE_API_KEY, which the supervisor's own
# environment does not carry (verified Dec 17 2026).
MC_OPENCODE_MODEL=${MC_OPENCODE_MODEL:-opencode/deepseek-v4.1-flash-free}

mc_log() {
  if declare -F log >/dev/null 2>&1; then
    log "$@"
  else
    echo "$(date '+%F %T %Z') $*"
  fi
}

mc_opencode_available() {
  [ -x "$MC_OPENCODE_BIN" ] || command -v opencode >/dev/null 2>&1
}

# Wait for Freebuff slot headroom for round $1, at most MC_FB_MAX_WAIT_SEC.
# Sets ROUND_ENGINE=freebuff when a slot is free, ROUND_ENGINE=opencode when the
# wait reached the cap (and OpenCode is installed). MC_FB_WAITED carries across the
# caller's launch-check retries; the caller resets it when a round launches.
# Uses fb_round_session / fb_session_exists / fb_slot_available from freebuff_engine.sh
# and never kills or takes over any fb_* session.
mc_fb_wait_or_fallback() {
  local n=$1 poll slot_ok
  poll=${MC_FB_POLL_SEC:-120}
  case "$poll" in
    ''|*[!0-9]*|0) poll=120 ;;
  esac
  sess=$(fb_round_session "$n")
  ROUND_ENGINE=freebuff
  while true; do
    if fb_session_exists "$sess"; then
      FB_WAIT_REASON="session $sess already exists (not ours to kill)"
      slot_ok=0
    elif fb_slot_available; then
      slot_ok=1
    else
      slot_ok=0
    fi
    if [ "$slot_ok" -eq 1 ]; then
      return 0
    fi
    if [ "${MC_FB_WAITED:-0}" -ge "$MC_FB_MAX_WAIT_SEC" ]; then
      if mc_opencode_available; then
        mc_log "FREEBUFF_SLOT timeout round $n: waited ${MC_FB_WAITED}s >= MC_FB_MAX_WAIT_SEC=${MC_FB_MAX_WAIT_SEC}s ($FB_WAIT_REASON); falling back to ENGINE=opencode for this round"
        ROUND_ENGINE=opencode
        return 0
      fi
      if [ -z "${MC_FB_NOOC_LOGGED:-}" ]; then
        mc_log "FREEBUFF_SLOT timeout round $n: waited ${MC_FB_WAITED}s >= MC_FB_MAX_WAIT_SEC=${MC_FB_MAX_WAIT_SEC}s but OpenCode not found ($MC_OPENCODE_BIN); continuing to wait for a Freebuff slot"
        MC_FB_NOOC_LOGGED=1
      fi
    fi
    if [ "${MC_FB_WAITED:-0}" -eq 0 ] || [ $(( ${MC_FB_WAITED:-0} % 1800 )) -eq 0 ]; then
      mc_log "FREEBUFF_SLOT wait round $n: $FB_WAIT_REASON; checking again in ${poll}s"
    fi
    sleep "$poll"
    MC_FB_WAITED=$(( ${MC_FB_WAITED:-0} + poll ))
  done
}

if [ "${MODEL_CONTINUOUS_LIB_ONLY:-0}" = "1" ]; then
  return 0 2>/dev/null || exit 0
fi

export PATH="/home/box/.local/bin:/usr/local/bin:${PATH:-/usr/bin}"
REPO=/workspace/master-betting
D=$REPO/research/model_continuous
cd "$REPO" || exit 1
mkdir -p "$D"

exec 9>"$D/supervisor.lock"
if ! flock -n 9; then
  echo "$(date '+%F %T %Z') another supervisor holds the lock; exiting" >> "$D/supervisor.log"
  exit 0
fi
echo $$ > "$D/supervisor.pid"

log() { echo "$(date '+%F %T %Z') $*" >> "$D/supervisor.log"; }
log "supervisor start pid $$ engine=$ENGINE"

ROUND_TIMEOUT=3h
MIN_RUNTIME=120
backoff=60
MAX_BACKOFF=1800

next_round() {
  local last
  last=$(ls -d "$D"/round_* 2>/dev/null | sed 's/.*round_//' | sort -n | tail -1)
  last=${last:-0}
  if [ "$last" -gt 0 ] && [ ! -s "$D/round_$last/REPORT.md" ]; then
    echo "$last"
  else
    echo $((last + 1))
  fi
}

prior_reports() {
  local f v
  for f in $(ls -d "$D"/round_* 2>/dev/null | sed 's/.*round_//' | sort -n | tail -5); do
    if [ -s "$D/round_$f/REPORT.md" ]; then
      v=$(grep -E '^VERDICT_SUMMARY:' "$D/round_$f/REPORT.md" | tail -1 || true)
      printf -- '- research/model_continuous/round_%s/REPORT.md %s\n' "$f" "${v:-"(no VERDICT_SUMMARY yet)"}"
    elif [ -s "$D/round_$f/codex.log" ] || ls "$D/round_$f"/codex.*.log >/dev/null 2>&1 || [ -s "$D/round_$f/freebuff.log" ] || ls "$D/round_$f"/freebuff.*.log >/dev/null 2>&1; then
      printf -- '- research/model_continuous/round_%s/ is incomplete; read PROMPT.md and the tail of any codex*.log and finish that work before starting something new.\n' "$f"
    fi
  done
}

gameline_note() {
  if [ -s "$REPO/research/gameline_backfill_2026-11-28/REPORT.md" ]; then
    echo "research/gameline_backfill_2026-11-28/REPORT.md now exists. Read it before any overlapping game-line work, and only continue leftovers it explicitly leaves open."
  else
    echo "research/gameline_backfill_2026-11-28/ is still in flight (no REPORT.md yet). Do not duplicate that job. If it finishes mid-round, read its REPORT before starting related work."
  fi
}

write_prompt() {
  local n=$1 R=$2
  local priors gnote
  priors=$(prior_reports)
  [ -n "$priors" ] || priors="- (no prior model_continuous REPORTs yet; this is an early round.)"
  gnote=$(gameline_note)
  cat > "$R/PROMPT.md" <<P
You are working in /workspace/master-betting (Blaine's betting model repo). This is model_continuous round $n. Work from this folder: research/model_continuous/round_$n/.

PERSONALITY: The Professor — deep, calibrated, evidence-first; builds the model that hits 75%+.
MINDSET: WE hit the targets — 75%+ main-line accuracy, then near-perfect alt lines.
No "nobody can" talk; report measured progress toward the target plainly. All existing hard rules still apply.

FIRST read and obey:
- BLAINE_STANDING_ORDERS.md (including §12 Do-not-touch, §13 Continuous research, and the section "Thinking & answer standard for ALL bots" from commit 5778f067e)
- research/codex_buckwild_2026-11-17/BLAINE_IDEA_BACKLOG.md
- research/model_continuous/IDEA_QUEUE.md
- Prior round reports (if any):
$priors

Then pick work from IDEA_QUEUE.md in this order:
1. If a ## CURRENT item is OPEN, do that item. It outranks P1–P5.
2. Otherwise pick the top P1–P5 item that is not BLOCKED.
3. Skip every BLOCKED item. Standing orders "Coaching lessons" (commit 6f7d0d08e): if an item came back BLOCKED twice for the same reason, leave it BLOCKED. Do not re-audit it, do not write another feasibility or readiness study, and do not preregister a prospective capture you cannot score this round.
4. P1 is locked BLOCKED until its named unblock condition in the queue is met. Never pick P1.
5. After that, OPEN scout hypotheses that can be scored on already-settled real Kalshi legs this round. Those scores are exposed diagnostics, not held-out OOS.

Grok Bot coaching Nov 29 12:25 AM PT: do not call exposed diagnostics out of sample. A recorded model p vs Kalshi ask vs settlement on a game that had already been seen, or that started before the rule was frozen, is an exposed real-Kalshi comparison. Count it as exposed_n, never as held-out OOS. held-out OOS > 0 only for legs that meet research/model_continuous/holdout_2026-11-29/PREREG.md (game start after T0, p and ask timed before start and at or after T0, settlement after T0, rule unchanged). If CURRENT is the Nov 29 holdout and no qualifying game has settled, the holdout check itself is WAITING with held-out OOS = 0. Do not score earlier dates. Do not mark BLOCKED. Do not invent held-out OOS. Grok Bot 7:31 PM PT Nov 29: do not end the round as an empty WAITING no-op and do not let the holdout be the only work. After the holdout check, in the same round, do the next CURRENT work already on IDEA_QUEUE.md: (1) printed Model % reliability vs hits on already-settled held-out sides, if not already written this date under research/model_continuous/reliability_2026-11-29/; (2) the frozen paper test in research/model_continuous/live_clock_2026-11-29/PREREG.md (clock-aware live p). Those two are part of the assigned work, not a "different item" to skip. Do not pick Scout hypotheses or other new-factor preregisters ahead of those two. Paper only. No production promote, no bets, no RFQs. Do not open Nov 29 live ticket settlements to fit or to choose a rule.

Mark the chosen item IN PROGRESS in the queue when you start, and DONE/BLOCKED with a one-line note and this round folder when you finish. If this round folder already has partial work (PREREG, logs, scripts), finish that work first. Exception: if this round's PROMPT was written before the CURRENT item existed and you already started a P1 re-audit, finish that audit quickly, then still do not reopen P1.

$gnote

HARD RULES:
- Paper only. Place NO bets, orders, RFQs, or any spending.
- Round 450's CBB p+ask capture stays sealed until about December 14 2026 (at least 14 Pacific dates from the freeze). Do not score, unseal, or open its outcomes before then. An earlier request to score it after December 3 finals is retracted.
- Commit locally only with \`git commit --only <your paths>\`. Never \`git add -A\`. Never \`git push\`. If .git/index.lock exists, wait 20s and retry.
- Never touch: the recorder, stall_watchdog, the :8787 app, Codex forever2.sh or its watchdog, the mass_search daemon (research/mass_search/daemon.sh and its PID), Firecrawl run_loop.sh, or \`*.box-store-snap-*\` files.
- Never touch live daemons or live databases except through those tools' own scripts. Open live DBs read-only (\`file:...?mode=ro\`, uri=True) unless a documented registry/promotion script must write, and then use only that script.
- Do not loosen promotion or certification gates. Recertify the honest-selected registry only via its own scripts and unchanged gates (see queue P1).
- Do not revert engine/alt_ladder.py's treatment of model p >= 0.95 as missing (commit dbe84858f).
- Genuinely new factors only; no re-slicing basic columns already in the model.
- Other Codex jobs are already running on this 8-core/16 GB box. Keep this to one focus, nice I/O, small extracts, <1.5 GB RSS, max 2 workers. Don't run any single command more than ~2.5 hours (the round itself is capped at ~3 hours).
- Firecrawl: bot cap 85k of the 100k plan; keep 15,000 credits reserved for Blaine (research/firecrawl_sources/CREDIT_FLOOR). Check the live balance before any Firecrawl use and stop if remaining would go <= 15,000. Log usage.
- Never invent numbers. Preregister before looking at outcomes. Test strictly out of sample against real Kalshi prices. Promote only OOS winners through the normal promotion paths; otherwise leave production alone and say so. Roll back anything that gets worse.
- Obey BLAINE_STANDING_ORDERS.md section "Thinking & answer standard for ALL bots" (commit 5778f067e): verify every number; never fabricate; write blunt conclusions; lead with counterarguments; include an explicit confidence level (high / moderate / low / unknown) in each REPORT.md verdict.
- Append any new idea leads to the end of research/codex_buckwild_2026-11-17/BLAINE_IDEA_BACKLOG.md (append only) and, if they should be tested later, to the Scout hypotheses section of IDEA_QUEUE.md.

Write research/model_continuous/round_$n/PREREG.md before testing and research/model_continuous/round_$n/REPORT.md after. REPORT.md should be plain English: what you tried, exact OOS counts vs real Kalshi prices, whether anything was promoted, and what to do next. Lead with the strongest counterargument to your own result, be blunt, and verify every number in the report. The verdict must state an explicit confidence level (high / moderate / low / unknown). The final line of REPORT.md MUST be:
VERDICT_SUMMARY: <one sentence with exact numbers; confidence: high|moderate|low|unknown>
Then commit your files with git commit --only.
P
}

while true; do
  if [ "$ENGINE" = "codex" ]; then
    until command -v codex >/dev/null 2>&1; do
      log "SUPERVISOR ALERT: codex not found on PATH ($PATH); retrying in 60s"
      sleep 60
      export PATH="/home/box/.local/bin:/usr/local/bin:${PATH:-/usr/bin}"
    done
  elif [ "$ENGINE" = "opencode" ]; then
    until mc_opencode_available; do
      log "SUPERVISOR ALERT: opencode not found ($MC_OPENCODE_BIN); retrying in 60s"
      sleep 60
    done
  else
    until [ -s "$FB_RUNNER" ] && command -v freebuff >/dev/null 2>&1 && command -v tmux >/dev/null 2>&1; do
      log "SUPERVISOR ALERT: freebuff runner/freebuff/tmux missing ($FB_RUNNER); retrying in 60s"
      sleep 60
      export PATH="/home/box/.local/bin:/usr/local/bin:${PATH:-/usr/bin}"
    done
  fi

  free_g=$(df --output=avail -BG / | tail -1 | tr -dc 0-9)
  if [ -n "$free_g" ] && [ "$free_g" -lt 12 ]; then
    log "LOW DISK ${free_g}G; not starting a round, sleeping 10m"
    sleep 600
    continue
  fi

  if no_new_data_should_skip; then
    log "NO_NEW_DATA skip hash=$(hash_score_inputs); sleeping ${NO_NEW_DATA_SLEEP}s instead of launching"
    sleep "$NO_NEW_DATA_SLEEP"
    continue
  fi

  n=$(next_round)
  R=$D/round_$n
  mkdir -p "$R"
  # Refresh the prompt from the current template unless this round already finished.
  if [ ! -s "$R/REPORT.md" ]; then
    write_prompt "$n" "$R"
  fi

  # Engine for this round (a Freebuff slot-wait timeout may switch it to opencode).
  ROUND_ENGINE=$ENGINE
  # Freebuff: wait for slot headroom BEFORE launching (never take the 5th slot),
  # at most MC_FB_MAX_WAIT_SEC (default 1800s); then fall back to OpenCode.
  if [ "$ENGINE" = "freebuff" ]; then
    mc_fb_wait_or_fallback "$n"
    if [ "$ROUND_ENGINE" = "freebuff" ]; then
    # Serialize the final check + launch, then re-check under the lock.
    exec 8>"$MC_FB_LAUNCH_LOCK"
    flock -w 60 8 || true
    if fb_session_exists "$sess" || ! fb_slot_available; then
      exec 8>&-
      MC_FB_WAITED=$(( ${MC_FB_WAITED:-0} + 60 ))
      log "FREEBUFF_SLOT wait round $n: headroom gone at launch check ($FB_WAIT_REASON); retrying in 60s"
      sleep 60
      continue
    fi
    fi
  fi

  MC_FB_WAITED=0
  MC_FB_NOOC_LOGGED=
  start=$(date +%s)
  if [ "$ROUND_ENGINE" = "codex" ]; then
    RLOG=$R/codex.log
    log "starting round $n (codex)"
    timeout "$ROUND_TIMEOUT" nice -n 5 codex exec --dangerously-bypass-approvals-and-sandbox -C "$REPO" -c model_reasoning_effort=xhigh "$(cat "$R/PROMPT.md")" > "$RLOG" 2>&1 < /dev/null &
  elif [ "$ROUND_ENGINE" = "opencode" ]; then
    RLOG=$R/opencode.log
    log "starting round $n (opencode model $MC_OPENCODE_MODEL)"
    {
      echo "You are OpenCode running model_continuous round $n (this replaces the usual Freebuff/codex round; Freebuff had no free slot)."
      echo "Hard rules for this round: research/paper only; never write any *.db / *.db-wal / *.db-shm (open SQLite read-only with file:<path>?mode=ro); never recursively grep data/ or *.db; never place bets, orders or RFQs; never touch recorders, kalshi_refresh_loop.sh, stall_watchdog, port 8787, forever2.sh or live models; never read or print credential files; never git push. You MAY write this round's files under research/model_continuous/round_$n/ (and update IDEA_QUEUE.md status lines as the prompt says) and you MAY commit locally with git commit --only <your paths>. Never start, kill, or take over any Freebuff/tmux session."
      echo
      cat "$R/PROMPT.md"
    } > "$R/opencode_prompt.txt"
    OC_BIN=$MC_OPENCODE_BIN
    [ -x "$OC_BIN" ] || OC_BIN=$(command -v opencode)
    (
      export PATH="$HOME/.opencode/bin:$PATH"
      # The message must come BEFORE -f: opencode's -f is an array option and
      # swallows any positional that follows it ("File not found").
      exec timeout $(( ${ROUND_TIMEOUT%h} * 3600 + 600 )) nice -n 5 "$OC_BIN" run \
        "Follow the attached prompt file exactly. Work in research/model_continuous/round_$n/ and finish by writing research/model_continuous/round_$n/REPORT.md." \
        --auto --format json -m "$MC_OPENCODE_MODEL" --title "mc_r$n" --dir "$REPO" -f "$R/opencode_prompt.txt"
    ) > "$RLOG" 2>&1 < /dev/null &
  else
    RLOG=$R/freebuff.log
    log "starting round $n (freebuff session $sess; $FB_WAIT_REASON before launch)"
    # run_freebuff.py prepends its own read-only safety rules, enforces --timeout, and
    # detects completion when REPORT.md is stable and the agent is idle.
    {
      echo "You are Freebuff running model_continuous round $n (this replaces the old codex exec round)."
      echo "Hard rules for this round: research/paper only; never write any *.db / *.db-wal / *.db-shm (open SQLite read-only with file:<path>?mode=ro); never recursively grep data/ or *.db; never place bets, orders or RFQs; never touch recorders, kalshi_refresh_loop.sh, stall_watchdog, port 8787, forever2.sh or live models; never read or print credential files; never git push. You MAY write this round's files under research/model_continuous/round_$n/ (and update IDEA_QUEUE.md status lines as the prompt says) and you MAY commit locally with git commit --only <your paths>. Never start, kill, or take over any other Freebuff/tmux session."
      echo
      cat "$R/PROMPT.md"
    } > "$R/freebuff_prompt.txt"
    (
      cd "$FB_DIR" || exit 1
      exec timeout $(( ${ROUND_TIMEOUT%h} * 3600 + 600 )) nice -n 5 python3 "$FB_RUNNER" \
        --name "mc_r$n" --prompt-file "$R/freebuff_prompt.txt" --cwd "$REPO" \
        --done-file "$R/REPORT.md" --timeout $(( ${ROUND_TIMEOUT%h} * 3600 )) \
        --idle-done "$MC_FB_IDLE_DONE" --keep --no-safety
    ) > "$RLOG" 2>&1 < /dev/null &
  fi
  cpid=$!
  if [ "$ROUND_ENGINE" = "freebuff" ]; then
    # Hold the launch lock until our session shows up in tmux (max ~90s).
    for _i in $(seq 1 45); do
      fb_session_exists "$sess" && break
      kill -0 "$cpid" 2>/dev/null || break
      sleep 2
    done
    exec 8>&-
  fi
  echo "$cpid" > "$R/pid"
  wait "$cpid"
  rc=$?
  elapsed=$(( $(date +%s) - start ))
  echo "$rc" > "$R/exit_code"
  echo "$elapsed" > "$R/elapsed_sec"

  if [ "$ROUND_ENGINE" = "freebuff" ]; then
    fb_pane=$(tmux capture-pane -p -t "$sess" 2>/dev/null || true)
    if printf '%s' "$fb_pane" | grep -qiE 'concurrent-session limit|take over|already have an active session'; then
      # Our session was blocked by the account limit. Close ONLY our own session.
      tmux kill-session -t "$sess" 2>/dev/null || true
      log "FREEBUFF_SLOT blocked round $n (concurrent-session limit seen); closed own $sess; waiting 600s"
      mv "$RLOG" "$R/freebuff.blocked.$(date +%s).log" 2>/dev/null || true
      sleep 600
      continue
    fi
    if fb_session_exists "$sess"; then
      tmux kill-session -t "$sess" 2>/dev/null || true
      log "closed own freebuff session $sess after round $n attempt"
    fi
  fi

  if grep -q "usage_limit_exceeded" "$RLOG" 2>/dev/null; then
    log "codex usage limit at round $n (rc=$rc, ${elapsed}s); sleeping 1h"
    mv "$RLOG" "$R/${RLOG##*/%.log}.limit.$(date +%s).log"
    sleep 3600
    continue
  fi

  if [ ! -s "$R/REPORT.md" ] && [ "$elapsed" -lt "$MIN_RUNTIME" ]; then
    log "fast failure round $n rc=$rc after ${elapsed}s; backing off ${backoff}s"
    mv "$RLOG" "$R/${RLOG##*/%.log}.fail.$(date +%s).log" 2>/dev/null || true
    sleep "$backoff"
    backoff=$((backoff * 2))
    if [ "$backoff" -gt "$MAX_BACKOFF" ]; then backoff=$MAX_BACKOFF; fi
    continue
  fi

  backoff=60
  if [ -s "$R/REPORT.md" ]; then
    v=$(grep -E '^VERDICT_SUMMARY:' "$R/REPORT.md" | tail -1 || true)
    log "round $n done rc=$rc ${elapsed}s ${v:-}"
    # Sleep 1800s after ANY finished round (WAITING or DONE) with 0 newly scored
    # real-Kalshi comparisons. Do not require the word WAITING: Dec 2 R416-R428
    # said "DONE ... 0 newly scored" and never slept. A naive grep for
    # '0 newly scored' also matches leftover "0 newly scored exposed" / Nov 29
    # clauses on productive rounds (R425 scored 1, R426 scored 2), so a positive
    # "N newly scored prospective/real-Kalshi/held-out" count cancels the sleep.
    sleep_zero=0
    if printf '%s' "$v" | grep -qE '0 (newly scored|new held-out|held-out)'; then
      sleep_zero=1
    fi
    if printf '%s' "$v" | grep -qE '[1-9][0-9]* newly scored (prospective|real-Kalshi|held-out)'; then
      sleep_zero=0
    fi
    if [ "$sleep_zero" -eq 1 ]; then
      record_zero_score_hash "$n"
      log "round scored 0 new real-Kalshi comparisons; stored input hash $(read_stored_zero_hash); sleeping 1800s before the next round"
      sleep 1800
    else
      if [ -z "$v" ] || ! printf '%s' "$v" | grep -qE '[0-9]+ newly scored'; then
        log "no-new-data guard: could not determine scored count from round $n verdict; will launch as usual"
      fi
      clear_zero_score_hash "$n"
    fi
  else
    log "round $n ended without REPORT.md rc=$rc ${elapsed}s; retrying after 120s"
    if [ "$rc" -eq 124 ]; then
      mv "$RLOG" "$R/${RLOG##*/%.log}.timeout.$(date +%s).log" 2>/dev/null || true
    else
      mv "$RLOG" "$R/${RLOG##*/%.log}.prev.$(date +%s).log" 2>/dev/null || true
    fi
    sleep 120
  fi
done
