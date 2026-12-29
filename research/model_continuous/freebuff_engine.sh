#!/usr/bin/env bash
# Freebuff engine helpers for research/model_continuous/supervisor.sh (Dec 16 2026).
#
# Why: Codex is out of usage until Jan 9 2027, so model_continuous rounds run on Freebuff.
# Freebuff allows at most 5 concurrent sessions box-wide; a 6th launch shows the
# concurrent-session limit / "Take over" prompt and can kill an active research session.
# So a model_continuous round:
#   - launches only when fewer than MC_FB_MAX_ACTIVE (default 4) fb_* tmux sessions exist,
#     i.e. it never takes the 5th (last) slot, which stays reserved for the Freebuff
#     research queues (queue_wave.py / queue_full_season_v2.py);
#   - launches only when no fb_* session was created in the last MC_FB_RECENT_SEC (120s),
#     so it cannot race a queue launch that has not shown up in tmux yet;
#   - holds an flock on research/freebuff_runs/.mc_freebuff_launch.lock from the check
#     until its own session exists (best effort: the queues do not take this lock);
#   - never kills, closes, or takes over any session it did not start. run_freebuff.py
#     kills a same-named session at start, so the round first refuses to launch if
#     fb_mc_r<N> already exists.
# Sourced by supervisor.sh. Safe to source on its own for checks.

FB_DIR=${FB_DIR:-/workspace/master-betting/research/freebuff_runs}
FB_RUNNER=${FB_RUNNER:-$FB_DIR/run_freebuff.py}
MC_FB_MAX_ACTIVE=${MC_FB_MAX_ACTIVE:-7}
MC_FB_RECENT_SEC=${MC_FB_RECENT_SEC:-120}
MC_FB_LAUNCH_LOCK=${MC_FB_LAUNCH_LOCK:-$FB_DIR/.mc_freebuff_launch.lock}
MC_FB_IDLE_DONE=${MC_FB_IDLE_DONE:-900}

# Print "name created" for every tmux session named fb_*.
fb_sessions() {
  tmux ls -F '#S #{session_created}' 2>/dev/null | awk '$1 ~ /^fb_/ {print $1, $2}'
}

fb_session_count() { fb_sessions | grep -c . || true; }

fb_session_exists() { fb_sessions | awk -v s="$1" '$1 == s {f=1} END {exit !f}'; }

# 0 if a Freebuff slot is free for model_continuous; 1 otherwise (reason in FB_WAIT_REASON).
fb_slot_available() {
  local now count recent line name created
  FB_WAIT_REASON=""
  now=$(date +%s)
  count=0; recent=0
  while read -r name created; do
    [ -n "$name" ] || continue
    count=$((count + 1))
    if [ -n "$created" ] && [ $((now - created)) -lt "$MC_FB_RECENT_SEC" ]; then recent=1; fi
  done < <(fb_sessions)
  if [ "$count" -ge "$MC_FB_MAX_ACTIVE" ]; then
    FB_WAIT_REASON="$count active fb_* sessions >= $MC_FB_MAX_ACTIVE"
    return 1
  fi
  if [ "$recent" -eq 1 ]; then
    FB_WAIT_REASON="$count active fb_* sessions but one was created < ${MC_FB_RECENT_SEC}s ago"
    return 1
  fi
  FB_WAIT_REASON="$count active fb_* sessions"
  return 0
}

# Session name for a round.
fb_round_session() { echo "fb_mc_r$1"; }
